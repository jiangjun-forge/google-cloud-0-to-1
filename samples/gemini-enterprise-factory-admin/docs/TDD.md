<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# Gemini Enterprise 어드민 거버넌스 모듈 기술 상세 설계서 (TDD)

본 문서는 사내 IT 어드민 및 클라우드 인프라 팀이 **벌크 배치(`batch-id`) 승격/회수, 미사용 에이전트/스킬 ROI 감사, 실시간 커넥터 동기화 헬스체크, BigQuery 사용량 텔레메트리 분석**을 통합 수행하기 위한 어드민 거버넌스 모듈의 기술 상세 설계서다.

---

## 1. 시스템 아키텍처 및 런타임 상호작용 시퀀스

```mermaid
sequenceDiagram
    actor Admin as IT / 클라우드 어드민
    participant Portal as Gemini Enterprise (/r/agents)
    participant Engine as Agent Engine / CLI (diagnose.py)
    participant DiscAPI as Discovery Engine (Agents & DataStores)
    participant MetricAPI as Cloud Logging & BigQuery

    Admin->>Engine: --batch-id bulk-* 또는 --connector-health 실행
    Engine->>DiscAPI: GET .../agents 및 .../dataStores 조회
    DiscAPI-->>Engine: 배치 소속 에이전트/스킬 및 커넥터 동기화 상태 반환

    alt --promote-batch <id>
        Engine->>DiscAPI: PATCH .../agents/{id} (sharingConfig=ALL_USERS)
        DiscAPI-->>Engine: 200 OK (일괄 공개 완료)
    else --cleanup-batch <id>
        Engine->>DiscAPI: DELETE .../agents/{id}
        DiscAPI-->>Engine: 200 OK (배치 일괄 회수 완료)
    else --connector-health
        Engine->>MetricAPI: 동기화 실패/토큰 만료/30~60일 미사용 ROI 감사 SQL 생성
        MetricAPI-->>Engine: 감사 결과 및 복구 가이드 반환
    end
    Engine-->>Portal: 거버넌스 감사 리포트(report.md) 출력
```

---

## 2. 요구 사항 추적성 매핑 (Traceability Matrix)

| 비즈니스 요구 사항 (BRD) | 기능적 기술 요구 사항 (FR) | 비기능적 기술 요구 사항 (NFR) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (벌크 배치 일괄 검증, 승격 및 회수) | **FR-01** (`--batch-id`, `--demote-batch`, `--promote-batch`, `--cleanup-batch`) | **NFR-01** (순수 Python 단일 실행) | `diagnose.py` |
| **BR-02** (에이전트, 스킬 및 커넥터 헬스체크) | **FR-02** (Discovery Engine 에이전트/커넥터 동기화 진단) | **NFR-02** (사내 서비스 계정 실행) | `diagnose.py` |
| **BR-03** (활성 사용자 및 30/60일 미사용 ROI 감사) | **FR-03** (BigQuery 미사용 좀비 ROI 감사 SQL 생성기) | **NFR-03** (결정론적 가상 실행 보장) | `diagnose.py` |
| **BR-04** (토큰 소비 톱 10 및 429 쓰로틀링 역추적) | **FR-04** (BigQuery 텔레메트리 및 429 에러 추적 SQL) | **NFR-01**, **NFR-03** | `diagnose.py` |
| **BR-05** (배치 상태/공유 제어 및 정리) | **FR-05** (배치 상태/공유 변경 및 삭제 도구) | **NFR-02**, **NFR-03** | `diagnose.py` |
| **BR-06** (원클릭 로그 싱크 및 콘솔 딥링크) | **FR-06** (Cloud Logging 싱크 빌더 및 콘솔 딥링크) | **NFR-01**, **NFR-02** | `diagnose.py` |
| **BR-07** (표준 리소스 라벨링 의무화) | **FR-06** (4대 표준 라벨 강제 주입) | **NFR-02** | `diagnose.py` |
| **BR-08** (에어갭 환경 회복 탄력성) | **FR-07** (2.0초 타임아웃 및 결정론적 폴백) | **NFR-04** | `diagnose.py`, `report.md` |

---

## 3. 기능 기술 요구 사항 명세 (Functional Requirements)

### FR-01: 벌크 배치(`batch-id`) 일괄 검증, 선별 비공개(`--demote-batch`) 및 회수
- `--batch-id`로 배치 소속 에이전트·스킬을 필터링 조회하고, 기본 `ALL_USERS` 노출 후 선별한 항목만 `--demote-batch`로 `PRIVATE` 전환, `--promote-batch`로 `ALL_USERS` 승격, 또는 `--cleanup-batch`로 일괄 회수한다.
- 권한 상승 방지를 위해 어드민·커넥터·커스텀 모듈은 GE App 접속자 권한 승계(EUC OAuth Pass-through) 또는 관리자 그룹 인가 경계 내에서 실행한다.

### FR-02: 에이전트, 스킬 및 커넥터 동기화/ACL 헬스체크 (`--connector-health`)
- Discovery Engine에 등록된 에이전트·스킬 목록과 연결된 `DataStore`/`DataConnector`의 동기화 상태(성공, 지연, OAuth 토큰 만료/실패)를 일괄 점검한다.

### FR-03: 활성 사용자 및 30/60일 미사용 ROI 감사 SQL
- 전사 감사 로그(`cloudaudit_googleapis_com_data_access`)에서 DAU/MAU 및 벌크 생성 후 30/60일 이상 호출 0건인 좀비 자산을 식별하는 BigQuery SQL을 생성한다.

### FR-04: 토큰 소비 톱 10 및 429 쓰로틀링 역추적 SQL
- 부서별/계정별/에이전트별 호출 빈도와 토큰 소비량 상위 10개 및 429 `RESOURCE_EXHAUSTED` 에러 피크를 추적하는 BigQuery SQL 팩을 제공한다.

### FR-05: 에이전트 배치 상태/공유 범위 제어 및 삭제
- 대상 에이전트를 키워드, 상태(`ENABLED`/`DISABLED`), 공유 범위(`ALL_USERS`/`PRIVATE`)로 일괄 제어한다.

### FR-06: 원클릭 로그 싱크, 4대 표준 라벨 및 콘솔 딥링크
- Cloud Logging -> BigQuery 로그 싱크 명령과 4대 표준 라벨(`managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-admin,env=sample,created-by=customer-engineer`), 콘솔 딥링크를 안내한다.

### FR-07: 에어갭 환경 회복 탄력성
- 외부 엔드포인트 조회 시 2.0초 타임아웃을 강제하고, `--dry-run` 또는 오프라인 환경에서도 결정론적 폴백으로 `report.md`를 생성한다.

---

## 4. 비기능 기술 요구 사항 명세 (Non-Functional Requirements)

- **NFR-01 (순수 Python 단일 실행)**: `python diagnose.py` 단일 명령으로 동작한다.
- **NFR-02 (4대 필수 라벨 및 PII 비노출)**: 생성 리소스에 4대 표준 라벨을 강제하고 자격 증명 평문 노출을 차단한다.
- **NFR-03 (결정론적 가상 실행)**: `--dry-run` 모드에서 `sample-project-id` 가명으로 전체 거버넌스 로직을 검증한다.
- **NFR-04 (타임아웃 방어)**: 2.0초~10.0초 소켓 타임아웃으로 프로세스 멈춤을 방지한다.

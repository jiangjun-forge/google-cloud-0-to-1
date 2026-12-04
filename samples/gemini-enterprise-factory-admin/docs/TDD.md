<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

> [!IMPORTANT]
> **구글 (Google LLC) 참조용 샘플 고지 사항**:
> 본 프로젝트의 모든 소스 코드와 문서는 Google LLC의 소유이며, Apache-2.0 라이선스에 따라 오직 **참조용 샘플 (Sample / Reference Only)** 목적으로만 제공된다. 프로덕션 환경에 그대로 사용할 수 없으며, 사전 통지 없이 언제든 내용이 수정, 변경 또는 삭제될 수 있다.

# 기술 상세 설계서 (TDD): Gemini Enterprise 어드민 및 배치 거버넌스 모듈 (`gemini-enterprise-factory-admin`)

본 문서는 `gemini-enterprise-factory-admin` 도구의 CLI 인터페이스, 환경 변수 폴백 규격, 기능 요구 사항(FR-01~) 및 산출물 검증 기준을 정의한다. 비즈니스 배경은 [BRD](BRD.md)에서, 4계층 시스템 토폴로지와 시퀀스 다이어그램 및 비기능 거버넌스(NFR-01~)는 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (벌크 배치 일괄 검증, 승격 및 회수) | **NFR-01** (순수 Python 단일 실행) | **FR-01** (`--batch-id`, `--demote-batch`, `--promote-batch`, `--cleanup-batch`) | `diagnose.py` |
| **BR-02** (에이전트, 스킬 및 커넥터 헬스체크) | **NFR-02** (4대 필수 라벨 및 PII 비노출) | **FR-02** (Discovery Engine 에이전트/커넥터 동기화 진단) | `diagnose.py` |
| **BR-03** (활성 사용자 및 30/60일 미사용 ROI 감사) | **NFR-03** (결정론적 가상 실행 보장) | **FR-03** (BigQuery 미사용 좀비 ROI 감사 SQL 생성기) | `diagnose.py` |
| **BR-04** (토큰 소비 톱 10 및 429 쓰로틀링 역추적) | **NFR-01**, **NFR-03** | **FR-04** (BigQuery 텔레메트리 및 429 에러 추적 SQL) | `diagnose.py` |
| **BR-05** (배치 상태/공유 제어 및 정리) | **NFR-02**, **NFR-03** | **FR-05** (배치 상태/공유 변경 및 삭제 도구) | `diagnose.py` |
| **BR-06** (원클릭 로그 싱크 및 콘솔 딥링크) | **NFR-01**, **NFR-02** | **FR-06** (Cloud Logging 싱크 빌더 및 콘솔 딥링크) | `diagnose.py` |
| **BR-07** (표준 리소스 라벨링 의무화) | **NFR-02** (4대 필수 라벨) | **FR-06** (4대 표준 라벨 강제 주입) | `diagnose.py` |
| **BR-08** (에어갭 환경 회복 탄력성) | **NFR-04** (타임아웃 방어) | **FR-07** (2.0초 타임아웃 및 결정론적 폴백) | `diagnose.py`, `report.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 실제 배포 없이 가상 실행으로 프로비저닝 명세와 거버넌스 로직을 검증한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `--project` | `str` | 자동 감지 (`PROJECT_ID`) | Google Cloud 프로젝트 ID. |
| `--batch-id` | `str` | `""` | 감사할 벌크 생성 배치 ID(예: `bulk-20261203-093000`). |
| `--catalog` | `str` | `None` | 선언적 어드민 카탈로그 파일 경로(`catalog.yaml`) 또는 원격 URL. |
| `--chip` | `str` | `None` | 어드민 관리 칩 번호(1~9) 또는 슬러그 직접 지정. |
| `--cleanup-batch` | `str` | `""` | 지정된 `batch-id` 테스트 자산을 일괄 회수한다. |
| `--connector-health` | flag (`bool`) | `False` | 연동된 `DataStore`/커넥터 동기화 및 ACL 헬스체크를 실행한다. |
| `--demote-batch` | `str` | `""` | 지정된 `batch-id` 자산을 선별 비공개(`PRIVATE`)로 전환한다. |
| `--deploy-engine` | flag (`bool`) | `False` | Agent Engine 프로비저닝을 실행한다(기본 실행과 동일). |
| `--ge-app-id` | `str` | 자동 감지 (`GE_APP_ID`) | Gemini Enterprise app 인스턴스 ID. |
| `--interactive` | flag (`bool`) | `False` | 로컬 대화형 번호 선택기를 가동한다. |
| `--location` | `str` | `global` (`LOCATION`) | Vertex AI 및 Discovery Engine 리전. |
| `--promote-batch` | `str` | `""` | 지정된 `batch-id` 자산을 `ALL_USERS`로 일괄 승격한다. |
| `--prompt` | `str` | `None` | 사용자 정의 어드민 문의 내용. |
| `--sa` | `str` | 환경 변수 (`ADMIN_SERVICE_ACCOUNT`) | 어드민 실행 대행 서비스 계정 이메일. |
| `--scaffold` | flag (`bool`) | `False` | 로컬 단일 어드민 가이드 생성 보조 모드를 실행한다. |

### 실전 호출 예시

```bash
# 1. 가상 실행 스모크 테스트
python diagnose.py --dry-run

# 2. 특정 벌크 배치 자산 감사 및 선별 비공개 전환
python diagnose.py --project my-ge-proj --ge-app-id my-app --batch-id bulk-20261203-093000 --demote-batch bulk-20261203-093000

# 3. 연동 커넥터 동기화 및 ACL 헬스체크 실행
python diagnose.py --connector-health

# 4. 테스트 배치 일괄 회수
python diagnose.py --cleanup-batch bulk-20261203-093000
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

설정값은 다음 5단계 우선순위로 확정된다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `--project` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `LOCATION` | Vertex AI 및 Discovery Engine 리전 | `--location` > `.env` > 기본값 `global` |
| `GE_APP_ID` | Gemini Enterprise app 인스턴스 ID | `--ge-app-id` > `.env` > Discovery Engine API 실시간 자동 탐지 |
| `ADMIN_SERVICE_ACCOUNT` | 어드민 실행 대행 서비스 계정 이메일 | `--sa` > `.env` > 기본 대행 서비스 계정 템플릿 |

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 벌크 배치(`batch-id`) 일괄 검증, 선별 비공개(`--demote-batch`) 및 회수
- `--batch-id`로 배치 소속 에이전트 및 스킬을 필터링 조회하고, 기본 `ALL_USERS` 노출 후 선별한 항목만 `--demote-batch`로 `PRIVATE` 전환, `--promote-batch`로 `ALL_USERS` 승격, 또는 `--cleanup-batch`로 일괄 회수한다.
- 권한 상승 방지를 위해 어드민, 커넥터 및 커스텀 모듈은 Gemini Enterprise app 접속자 권한 승계(EUC OAuth Pass-through) 또는 관리자 그룹 인가 경계 내에서 실행한다.

### FR-02: 에이전트, 스킬 및 커넥터 동기화/ACL 헬스체크 (`--connector-health`)
- Discovery Engine에 등록된 에이전트 및 스킬 목록과 연결된 `DataStore`/`DataConnector`의 동기화 상태(성공, 지연, OAuth 토큰 만료/실패)를 일괄 점검한다.

### FR-03: 활성 사용자 및 30/60일 미사용 ROI 감사 SQL
- 전사 감사 로그(`cloudaudit_googleapis_com_data_access`)에서 DAU/MAU 및 벌크 생성 후 30/60일 이상 호출 0건인 좀비 자산을 식별하는 BigQuery SQL을 생성한다.

### FR-04: 토큰 소비 톱 10 및 429 쓰로틀링 역추적 SQL
- 부서별/계정별/에이전트별 호출 빈도와 토큰 소비량 상위 10개 및 429 `RESOURCE_EXHAUSTED` 에러 피크를 추적하는 BigQuery SQL 팩을 제공한다.

### FR-05: 에이전트 배치 상태/공유 범위 제어 및 삭제
- 대상 에이전트를 키워드, 상태(`ENABLED`/`DISABLED`), 공유 범위(`ALL_USERS`/`PRIVATE`)로 일괄 제어한다.

### FR-06: 원클릭 로그 싱크, 4대 표준 라벨 및 콘솔 딥링크
- Cloud Logging에서 BigQuery로 이어지는 로그 싱크 명령과 4대 표준 라벨(`managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-admin,env=sample,created-by=customer-engineer`), 콘솔 딥링크를 안내한다.

### FR-07: 에어갭 환경 회복 탄력성
- 외부 엔드포인트 조회 시 2.0초 타임아웃을 강제하고, `--dry-run` 또는 오프라인 환경에서도 결정론적 폴백으로 `report.md`를 생성한다.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 실행 시 동일 디렉터리에 `report.md`를 자동 생성 및 덮어쓰기하며, 프로비저닝 명세, 배치 거버넌스 결과, 커넥터 헬스체크, BigQuery 감사 SQL 및 정리 명령어를 포함한다.
- **스모크 테스트 검증**:
  - `python diagnose.py --help` 실행 시 종료 코드 0과 함께 전체 17개 CLI 옵션이 출력되어야 한다.
  - `python diagnose.py --dry-run` 실행 시 외부 API 호출 없이 `sample-project-id` 가명으로 `report.md`가 정상 생성되어야 한다.

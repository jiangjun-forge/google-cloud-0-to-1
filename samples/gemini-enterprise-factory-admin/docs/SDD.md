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

# 시스템 설계서 (SDD): Gemini Enterprise 어드민 및 배치 거버넌스 모듈 (`gemini-enterprise-factory-admin`)

본 문서는 사내 IT 어드민과 운영 담당자가 Gemini Enterprise app의 벌크 배치(`batch-id`) 일괄 검증, 승격(`ALL_USERS`), 선별 비공개(`PRIVATE`), 회수, 커넥터 동기화/ACL 헬스체크, 30/60일 미사용 ROI 감사 및 BigQuery 텔레메트리 분석을 통합 수행하기 위한 시스템 아키텍처, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 규약을 정의한다. 비즈니스 배경은 [BRD](BRD.md)에서, 테스트 전략, 테스트 케이스(`FR/NFR -> TC`) 및 세부 CLI 호출 옵션은 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Client["1. 사용자 인터랙션 (Gemini Enterprise 웹 포털)"]
        AdminUser["사내 IT 어드민 / 운영 담당자"] -->|"1. 자연어 관리 및 감사 질의"| GEApp["Gemini Enterprise app<br/>사내 갤러리 (/r/agents)"]
    end

    subgraph Security["2. 보안 및 인가 경계 (Security & IAM Boundary)"]
        AdminGuard["관리자 그룹 인가 및 EUC OAuth Pass-through<br/>(roles/discoveryengine.admin, roles/aiplatform.user)"]
    end

    subgraph Runtime["3. Agent Engine 호스팅 런타임 (Google ADK)"]
        Engine["Agent Engine<br/>(Gemini Flash)"]
        Tools["내장 어드민 도구 8종<br/>(목록 조회 / 배치 제어 / 감사 SQL / 콘솔 딥링크)"]
        Engine -->|"3. 내장 어드민 도구 실행"| Tools
    end

    subgraph Backend["4. Gemini Enterprise 및 로그 백엔드"]
        DiscEng["Discovery Engine API<br/>(에이전트 레지스트리 & 커넥터)"]
        Audit["BigQuery 감사 데이터셋 & Cloud Logging"]
    end

    GEApp -->|"2. 어드민 세션 인가 검증"| AdminGuard
    AdminGuard -->|"인가 통과"| Engine
    Tools -->|"4. 에이전트 및 Data Store 조회/제어"| DiscEng
    Tools -->|"5. 감사 SQL 및 싱크 가이드 반환"| Audit
    Tools -->|"6. 조치 결과 및 콘솔 딥링크 반환"| GEApp

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class AdminUser,GEApp portal;
    class AdminGuard security;
    class Engine,Tools runtime;
    class DiscEng,Audit backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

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

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

- **핵심 설계 원리 (Core Design Rationale)**: 사내 임직원이 대량으로 에이전트와 스킬을 생성하는 환경에서는 테스트/좀비 자산 스프롤(Sprawl)과 커넥터 동기화 장애를 단일 제어 평면에서 통제해야 한다. 본 모듈은 Agent Engine(Google ADK) 기반 어드민 전담 에이전트와 CLI 제어기(`diagnose.py`)를 결합하여 `batch-id` 단위 일괄 승격, 선별 비공개, 회수, 커넥터 헬스체크 및 BigQuery ROI 감사 SQL을 통합 제공한다.
- **보안 및 최소 권한 경계**: 권한 상승 방지를 위해 어드민 제어 모듈은 Gemini Enterprise app 접속자 권한 승계(EUC OAuth Pass-through) 또는 관리자 그룹 인가 경계 내에서만 실행한다. Discovery Engine 제어(`roles/discoveryengine.admin`), Agent Engine 실행(`roles/aiplatform.user`), 로그 싱크 구성(`roles/logging.configWriter`), BigQuery 감사 조회(`roles/bigquery.dataViewer`) 권한으로 역할을 분리한다.
- **복원력 및 폴백 설계**: 외부 엔드포인트 조회 시 2.0초~10.0초 소켓 타임아웃을 강제하여 에어갭 또는 오프라인 환경에서도 프로세스 멈춤을 방지한다. `--dry-run` 모드에서는 실제 배포나 삭제 없이 `sample-project-id` 가명으로 전체 거버넌스 로직과 `report.md` 생성을 결정론적으로 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **순수 Python 단일 실행 및 비대화형 호환** | `python diagnose.py` 단일 명령으로 동작하며 `not sys.stdin.isatty()` 비대화형 CI/CD 환경에서도 입력 대기 없이 종료한다. |
| **NFR-02** | **EUC OAuth 최소 권한 경계 및 PII 비노출** | 어드민 제어는 EUC OAuth Pass-through 또는 관리자 그룹 인가 경계 내에서 수행하며, 자격 증명 평문과 개인 식별 정보(PII) 노출을 차단한다. |
| **NFR-03** | **결정론적 가상 실행 보장** | `--dry-run` 모드에서 `sample-project-id` 및 `sample-ge-app-id` 가명으로 실제 배포나 삭제 없이 전체 거버넌스 로직을 검증한다. |
| **NFR-04** | **외부 호출 소켓 타임아웃 방어** | 모든 외부 API 및 엔드포인트 조회에 2.0초~10.0초 소켓 타임아웃을 강제하여 프로세스 멈춤(Hang)을 방지한다. |
| **NFR-05** | **기본 모델 및 리전 규약 준수** | Gemini 실행 모델 기본값(`gemini-4-hydrogen`), Discovery Engine 및 Gemini 호출 리전 `global`, 일반 GCP 인프라 기본 리전 `asia-northeast3` 표준을 준수한다. |

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 (`FR-*`) | SDD 비기능 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (벌크 배치 일괄 검증, 승격 및 회수) | **FR-01** (`--batch-id`, `--demote-batch`, `--promote-batch`, `--cleanup-batch`) | **NFR-01** (순수 Python 단일 실행) | `diagnose.py` |
| **BR-02** (에이전트, 스킬 및 커넥터 헬스체크) | **FR-02** (Discovery Engine 에이전트/커넥터 동기화 진단) | **NFR-02** (EUC OAuth 최소 권한 경계) | `diagnose.py` |
| **BR-03** (활성 사용자 및 30/60일 미사용 ROI 감사) | **FR-03** (BigQuery 미사용 좀비 ROI 감사 SQL 생성기) | **NFR-03** (결정론적 가상 실행 보장) | `diagnose.py` |
| **BR-04** (토큰 소비 톱 10 및 429 쓰로틀링 역추적) | **FR-04** (BigQuery 텔레메트리 및 429 에러 추적 SQL) | **NFR-03** (결정론적 가상 실행 보장) | `diagnose.py` |
| **BR-05** (배치 상태/공유 제어 및 정리) | **FR-05** (배치 상태, 공유 범위 변경 및 삭제 도구) | **NFR-02** (EUC OAuth 최소 권한 경계) | `diagnose.py` |
| **BR-06** (원클릭 로그 싱크 및 콘솔 딥링크) | **FR-06** (Cloud Logging 싱크 빌더 및 콘솔 딥링크) | **NFR-05** (기본 모델 및 리전 규약) | `diagnose.py`, `report.md` |
| **BR-07** (표준 리소스 라벨링 적용 의무화) | **FR-07** (어드민 인프라 및 BigQuery 4대 표준 라벨 주입) | **NFR-05** (기본 모델 및 리전 규약) | `diagnose.py`, `report.md` |
| **BR-08** (에어갭 환경 회복 탄력성) | **FR-08** (2.0초 타임아웃 및 결정론적 폴백 `report.md`) | **NFR-04** (외부 호출 소켓 타임아웃 방어) | `diagnose.py`, `report.md` |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

### FR-01: 벌크 배치(`batch-id`) 일괄 검증, 선별 비공개, 승격 및 회수
- **연관 BR**: `BR-01`
- **구현 상세**: `--batch-id`로 배치 소속 에이전트 및 스킬을 필터링 조회하고, `--demote-batch`로 선별 비공개(`PRIVATE`) 전환, `--promote-batch`로 전사 공개(`ALL_USERS`) 승격, `--cleanup-batch`로 일괄 회수를 수행한다.

### FR-02: 에이전트, 스킬 및 커넥터 동기화, ACL 헬스체크
- **연관 BR**: `BR-02`
- **구현 상세**: `--connector-health` 실행 시 Discovery Engine에 등록된 에이전트, 스킬 및 연결된 `DataStore`/`DataConnector`의 동기화 상태(성공, 지연, OAuth 토큰 만료 및 실패)를 일괄 점검하여 표로 반환한다.

### FR-03: 활성 사용자 및 30/60일 미사용 좀비 ROI 감사 SQL 생성
- **연관 BR**: `BR-03`
- **구현 상세**: 전사 감사 로그(`cloudaudit_googleapis_com_data_access`)에서 부서별 DAU/MAU와 벌크 생성 후 30일/60일 이상 호출 0건인 좀비 에이전트 및 스킬을 식별하는 BigQuery SQL을 생성한다.

### FR-04: 토큰 소비 톱 10 및 429 쓰로틀링 역추적 SQL 생성
- **연관 BR**: `BR-04`
- **구현 상세**: 부서별, 계정별, 에이전트별 호출 빈도와 토큰 소비량 상위 10개 및 429 `RESOURCE_EXHAUSTED` 할당량 초과 피크를 역추적하는 BigQuery SQL 팩을 제공한다.

### FR-05: 에이전트 배치 상태, 공유 범위 제어 및 삭제 도구
- **연관 BR**: `BR-05`
- **구현 상세**: 테스트 및 방치 에이전트를 키워드, 배치 ID, 상태(`ENABLED`/`DISABLED`), 공유 범위(`ALL_USERS`/`PRIVATE`)로 필터링하고 일괄 비활성화, 공유 범위 변경 및 정리 삭제를 실행한다.

### FR-06: 원클릭 Cloud Logging 싱크 및 콘솔 딥링크 안내
- **연관 BR**: `BR-06`
- **구현 상세**: Cloud Logging 감사 로그를 BigQuery로 라우팅하는 로그 싱크 구성 스크립트와 Google Cloud Console Gemini Enterprise Admin 딥링크(Bare URL)를 출력한다.

### FR-07: 어드민 인프라 및 BigQuery 4대 표준 라벨 주입
- **연관 BR**: `BR-07`
- **구현 상세**: 생성되는 모든 어드민 인프라 및 BigQuery 리소스 명령어에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-admin`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입한다.

### FR-08: 에어갭 및 오프라인 환경 2.0초 타임아웃 폴백과 `report.md` 생성
- **연관 BR**: `BR-08`
- **구현 상세**: 외부 엔드포인트 조회 시 2.0초 타임아웃을 강제하고, `--dry-run` 또는 오프라인 환경에서도 결정론적 폴백을 적용해 중단 없이 `report.md`를 생성한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `--project` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `LOCATION` | Vertex AI 및 Discovery Engine 리전 | `--location` > `.env` > 기본값 `global` |
| `GE_APP_ID` | Gemini Enterprise app 인스턴스 ID | `--ge-app-id` > `.env` > Discovery Engine API 실시간 자동 탐지 |
| `ADMIN_SERVICE_ACCOUNT` | 어드민 실행 대행 서비스 계정 이메일 | `--sa` > `.env` > 기본 대행 서비스 계정 템플릿 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다. 기본 실행 모드 외의 세부 CLI 호출 옵션은 [TDD](TDD.md)를 참고한다.

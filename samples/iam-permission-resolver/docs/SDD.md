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

# 시스템 설계서 (SDD): GCP IAM 권한 거부(403) 감사 역추적 및 원클릭 복구 (`iam-permission-resolver`)

본 문서는 `iam-permission-resolver`의 4계층 시스템 런타임 토폴로지, 종단간 제어 시퀀스, 최소 권한 매핑 설계 원리, 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

개발자 및 서비스 계정의 API 호출이 Cloud IAM 인가 경계에서 403 거부될 때 Cloud Logging 데이터 액세스 감사 로그를 역추적하여 최소 권한 IAM 역할과 복구 명령어를 산출하는 4계층 토폴로지다.

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: Identity & Caller Ingress (호출 주체 인그레스)"]
        Developer["개발자 사용자 계정 (user:developer@example.com)"]
        ServiceAccount["서비스 계정 (serviceAccount:app-sa@...)"]
        SecOps["보안 관리자 / SecOps 팀"]
    end

    subgraph Layer2["Layer 2: Cloud IAM & Access Boundary (인가 및 권한 경계)"]
        IAMPolicy["Cloud IAM 정책 바인딩 (Project/Resource Level)"]
        LeastPrivilege["최소 권한 매핑 엔진 (roles/editor 남발 방지)"]
        MarkerRoles["원클릭 gcloud add-iam-policy-binding 처방"]
    end

    subgraph Layer3["Layer 3: Diagnostic & Audit Runtime (감사 분석 런타임)"]
        AuditLogs["Cloud Logging (cloudaudit.googleapis.com/data_access)"]
        ResolverCLI["diagnose.py 403 권한 거부 역추적기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Protected GCP Services (보호 대상 리소스)"]
        VertexAI["Vertex AI API (aiplatform.endpoints.predict)"]
        BigQuery["BigQuery 데이터셋 및 잡 실행"]
        CloudStorage["Cloud Storage 버킷 및 객체"]
    end

    Developer -->|API 호출 시도| IAMPolicy
    ServiceAccount -->|배치 호출 시도| IAMPolicy
    IAMPolicy -->|권한 부족 시 403 거부| AuditLogs
    IAMPolicy -->|인가 성공 시| VertexAI
    IAMPolicy -->|인가 성공 시| BigQuery
    IAMPolicy -->|인가 성공 시| CloudStorage
    SecOps --> ResolverCLI
    ResolverCLI --> AuditLogs
    ResolverCLI --> LeastPrivilege
    LeastPrivilege --> MarkerRoles
    ResolverCLI --> ReportOutput
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

Cloud Audit Logs의 데이터 액세스 감사 로그(`cloudaudit.googleapis.com/data_access`)에서 403 권한 거부(`status.code=7`) 이벤트를 역추적하고, 서비스별 최소 권한(Least Privilege) IAM 역할을 매핑하여 즉시 복구 명령어를 처방한다.

```mermaid
sequenceDiagram
    actor Caller as 개발자 / 서비스 계정
    participant Svc as 대상 GCP 서비스 (Vertex AI / BigQuery)
    participant Logging as Cloud Logging (감사 로그)
    participant SecOps as 보안 관리자 / 인프라 팀
    participant CLI as 진단 CLI (diagnose.py)
    participant Report as 진단 리포트 생성기 (report.md)

    Caller->>Svc: API 호출 (GenerateContent 등)
    Svc-->>Caller: 403 PERMISSION_DENIED (권한 부족)
    Svc->>Logging: cloudaudit.googleapis.com/data_access 기록 (실패 계정, 누락 권한)

    rect rgb(240, 245, 255)
    note right of CLI: 진단 단계: 실패 이벤트 역추적 및 최소 권한 매핑
    SecOps->>CLI: python diagnose.py --dry-run
    CLI->>Logging: entries.list(filter='severity>=ERROR AND protoPayload.status.code=7')
    Logging-->>CLI: LogEntries (실패 계정, 대상 서비스, 메서드명, 에러 메시지)
    CLI->>CLI: 최소 권한 매핑 (aiplatform.user, bigquery.dataEditor 등)
    CLI->>Report: generate_markdown_report()
    Report-->>SecOps: 실패 내역 표, gcloud 바인딩 명령어 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- 403 권한 거부 장애 대응 시 정확한 누락 권한을 파악하지 못해 `roles/editor` 또는 `roles/owner` 같은 과다 권한을 임시 부여하는 보안 사고를 원천 차단한다.
- Cloud Logging 감사 로그에서 `protoPayload.status.code=7` 실패 이벤트의 주체 유형(`user:` vs `serviceAccount:`), 대상 서비스 및 실패 메서드를 정밀 파싱하여 최소 권한 원칙(Least Privilege)에 부합하는 단일 역할(`roles/aiplatform.user`, `roles/bigquery.dataEditor` 등)과 실행 가능한 `gcloud projects add-iam-policy-binding` 명령어를 자동 생성한다.

### 보안 경계 및 복원력 설계
- **읽기 전용 감사 경계**: 진단 자체는 `roles/logging.viewer` 권한으로 감사 로그만 읽기 전용 조회하며 IAM 정책을 자동 변조하지 않는다. 생성된 복구 명령어의 최종 실행은 `roles/resourcemanager.projectIamAdmin` 보유자가 검토 후 수행한다.
- **비대화형 및 가상 실행 복원력**: `sys.stdin.isatty()` 검증으로 자동화 환경 입력 대기를 방지하며, `--dry-run` 모드에서 외부 Cloud Logging 호출 없이 모의 403 실패 3건과 최소 권한 처방을 즉시 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 읽기 권한(`roles/logging.viewer`)만 요구하며, 복구 명령어 집행 시에도 `roles/resourcemanager.projectIamAdmin` 범위에서 최소 역할만 바인딩한다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: `report.md` 저장 시 스크립트 실행 작업 디렉터리(`cwd`)와 무관하게 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 파일 유실을 방지한다.

### 거버넌스 및 리전 정책
- **4대 필수 표준 라벨**: 연계 리소스 및 정책 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=iam-permission-resolver`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.
- **비식별화 기준**: 모의 실행 및 문서 표본에서는 `sample-project-id` 및 `example.com` 표준 가명 계정만 사용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 감사 조회 범위 확정) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (403 권한 거부 감사 로그 역추적 및 최소 권한 매핑) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`fetch_audit_denials`, `parse_denial_events`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_scenario`, `--dry-run`) |
| **BR-04** (원클릭 복구 명령 및 표준 리포트 생성) | **FR-04** (직관적 콘솔 조치 가이드 및 리포트 자동 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 감사 조회 범위 확정) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (403 권한 거부 감사 로그 역추적 및 최소 권한 매핑) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |
| **BR-04** (원클릭 복구 명령 및 표준 리포트 생성) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--config`, `--days`, `--dry-run`, `--limit`, `--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트 및 조회 범위를 자동 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: Cloud Logging 데이터 액세스 감사 로그(`protoPayload.status.code=7`)에서 실패 주체, 대상 서비스, 메서드 및 누락 권한을 추출해 최소 권한 IAM 역할을 매핑한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 Cloud Logging API 호출을 우회하고 내장된 3건의 모의 권한 거부 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리포트 자동 생성
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 완료 시 `report.md`를 자동 생성(덮어쓰기)하고, Google Cloud IAM 콘솔 URL(Bare URL 표준)과 계정 유형별 `gcloud projects add-iam-policy-binding` 명령어를 출력한다.

### FR-05: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-05`
- **구현 상세**: 연계 리소스 및 정책 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=iam-permission-resolver`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 감사 로그 조회 대상 GCP 프로젝트 ID | 미지정 시 `gcloud config get-value project` 자동 감지 |
| `DAYS` | Cloud Logging 조회 최근 기간 (일) | `7` |
| `LIMIT_COUNT` | 역추적할 실패 로그 최대 출력 건수 | `5` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

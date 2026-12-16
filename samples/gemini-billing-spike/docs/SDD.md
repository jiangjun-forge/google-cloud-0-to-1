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

# 시스템 설계서 (SDD): Gemini API 비용 급증 원인 진단 (`gemini-billing-spike`)

본 문서는 데이터 액세스 감사 로그(Audit Logs)가 비활성화된 상태에서도 Cloud Monitoring 기본 지표(`serviceruntime.googleapis.com`)를 통해 Gemini 호출 비용 급증 유발 자격 증명(API 키, 서비스 계정, OAuth)을 규명하는 시스템 아키텍처, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 규약을 정의한다. 비즈니스 배경은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["1. 클라이언트 및 인입 계층 (Traffic Ingress Layer)"]
        Caller["외부 호출자 / 배치 잡 / 클라이언트 앱"] -->|"API 요청 (헤더에 인증 정보 포함)"| Endpoint["Google Cloud API 엔드포인트<br/>(Vertex AI / Generative Language API)"]
        FinOps["FinOps 엔지니어 / 관리자"] -->|"1. 비용 급증 진단 실행"| CLI["진단 컨트롤러<br/>(diagnose.py)"]
    end

    subgraph Layer2["2. 인증 수단 및 자격 증명 경계 (Credential Boundary)"]
        APIKey{"API 키 (apikey:AIzaSy...)"}
        SAKey{"서비스 계정 (serviceAccount:...)"}
        OAuth{"OAuth 클라이언트 (oauth2:...)"}
    end

    subgraph Layer3["3. 모니터링 원격 측정 런타임 (Telemetry & Analysis Runtime)"]
        Engine["시계열 분석 및 주체별 집계 엔진<br/>(serviceruntime.googleapis.com 지표 분해)"]
        FixGen["원클릭 차단 처방 생성기<br/>(API 키 삭제 & IAM 회수 명령어)"]
        Engine --> FixGen
    end

    subgraph Layer4["4. 대상 클라우드 백엔드 인프라 (Target Backend Infrastructure)"]
        Metrics[("Cloud Monitoring<br/>(플랫폼 기본 무료 메트릭)")]
        IAMAdmin["Cloud IAM & API Keys 콘솔<br/>(자격 증명 비활성화/삭제)"]
        BillingAlert["Cloud Billing<br/>(예산 및 쿼터 한도 가드)"]
    end

    Endpoint --> Layer2
    Layer2 -->|"기본 플랫폼 텔레메트리 자동 기록"| Metrics

    CLI -->|"2. 권한 확인 및 메트릭 쿼리"| Metrics
    Metrics -->|"시계열 데이터 스트림"| Engine
    FixGen -->|"3. 키 삭제 및 쿼터 차단"| IAMAdmin
    FixGen -->|"4. 재발 방지 예산 설정"| BillingAlert

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class Caller,FinOps,CLI portal;
    class Endpoint,APIKey,SAKey,OAuth security;
    class Engine,FixGen runtime;
    class Metrics,IAMAdmin,BillingAlert backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor FinOps as FinOps 엔지니어 / 인프라 관리자
    participant CLI as 진단 CLI (diagnose.py)
    participant Monitoring as Cloud Monitoring API
    participant Engine as 시계열 점유율 집계 엔진
    participant Console as Cloud IAM & API Keys 콘솔

    FinOps->>CLI: python diagnose.py --days 7

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: Cloud Monitoring 플랫폼 시계열 지표 수집
    CLI->>Monitoring: timeSeries.list(metric.type="serviceruntime.googleapis.com/api/request_count")
    Monitoring-->>CLI: 서비스/메서드/자격증명 라벨 시계열 반환
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 인증 수단별 호출 점유율 및 급증 역추적
    CLI->>Engine: aggregate_by_credential(time_series)
    Engine->>Engine: apikey vs serviceAccount vs oauth2 비율 산출
    Engine->>Engine: 80% 이상 트래픽 집중된 유출 의심 자격 증명 식별
    Engine-->>CLI: 이상 징후 분석 결과 반환
    end

    rect rgb(255, 245, 240)
    note right of CLI: 3단계: 즉각 차단 명령어 및 예산 가드 합성
    CLI->>Console: build_remediation_commands(credential_id)
    Console-->>CLI: API 키 삭제/제한 gcloud 명령어 도출
    end

    CLI-->>FinOps: 자격 증명별 점유율 표 및 report.md 생성
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

- **핵심 설계 원리 (Core Design Rationale)**: 사내 프로젝트에서 데이터 액세스 감사 로그가 꺼져 있더라도 Google Cloud 플랫폼은 `serviceruntime.googleapis.com/api/request_count` 지표를 기본 무료로 90일간 보관한다. 본 도구는 해당 시계열의 `credential_id` 라벨(`apikey:`, `serviceAccount:`, `oauth2:`)과 API 메서드(`GenerateContent`, `StreamGenerateContent`)를 분해 집계하여, 유출된 API 키나 무한 루프 서비스 계정을 1분 내에 특정하고 격리 처방을 제시한다.
- **보안 및 최소 권한 경계**: 진단 CLI는 순수 읽기 전용으로 동작하며 `roles/monitoring.viewer`(또는 `roles/viewer`) 권한만 요구한다. API 키 삭제나 서비스 계정 키 비활성화는 운영자가 Google Cloud Console에서 직접 확인 후 실행하도록 변경 경계를 분리한다.
- **복원력 및 폴백 설계**: `--dry-run` 모드에서 외부 Cloud Monitoring 호출을 우회하고 내장 시뮬레이션 시계열(148,250건)로 1초 이내에 리포트를 검증한다. 비대화형 환경(`not sys.stdin.isatty()`)에서도 입력 대기 없이 기본 조회 기간(90일)과 활성 프로젝트를 자동 적용한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 읽기 권한(`roles/monitoring.viewer`, `roles/viewer`)만을 요구하며 API 키 삭제나 정책 변경을 자동 집행하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 기본 리포트 내에 실제 프로젝트 ID, 실제 API 키, 개인 식별 정보(PII)를 하드코딩하지 않고 `sample-project-id` 가명만 사용하며, 모든 외부 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-04 (기본 리전 규약 준수)**: Gemini API 호출 리전 `global`과 일반 클라우드 인프라 기본 리전 `asia-northeast3` 표준을 일관되게 준수한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 조회 기간 자동 탐지) | **FR-01** (계층형 설정 및 조회 기간 파싱) | `diagnose.py` |
| **BR-02** (Cloud Monitoring 지표 기반 자격 증명 역추적) | **FR-02** (`serviceruntime` 자격 증명별 점유율 집계) | `diagnose.py` |
| **BR-03** (이상 자격 증명 차단 CLI 및 콘솔 가이드) | **FR-03** (차단 처방 명령어 및 콘솔 Bare URL 생성) | `diagnose.py` |
| **BR-04** (가상 실행 기반 무과금 사전 검증) | **FR-04** (`--dry-run` 시뮬레이션 스모크 모드) | `diagnose.py` |
| **BR-05** (마크다운 진단 리포트 자동 생성) | **FR-05** (`report.md` 렌더링 및 덮어쓰기) | `diagnose.py`, `report.md` |
| **BR-06** (재발 방지 리소스 4대 표준 라벨링 준수) | **FR-06** (예산 알림 및 로깅 가이드 4대 표준 라벨 주입) | `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 조회 기간 자동 탐지) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (Cloud Monitoring 지표 기반 자격 증명 역추적) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (이상 자격 증명 차단 CLI 및 콘솔 가이드) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-04** (가상 실행 기반 무과금 사전 검증) | **NFR-03** (민감 정보 비식별화) |
| **BR-05** (마크다운 진단 리포트 자동 생성) | **NFR-03** (민감 정보 비식별화) |
| **BR-06** (재발 방지 리소스 4대 표준 라벨링 준수) | **NFR-04** (기본 리전 규약 준수) |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

### FR-01: 계층형 환경 설정 및 조회 기간 파싱
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`-p`/`--project`, `-d`/`--days`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 분석 대상 프로젝트와 시계열 조회 기간(기본 90일)을 확정한다.

### FR-02: Cloud Monitoring 기본 지표 기반 자격 증명별 점유율 집계
- **연관 BR**: `BR-02`
- **구현 상세**: `serviceruntime.googleapis.com/api/request_count` 지표를 수집하여 `credential_id` 유형(`apikey:`, `serviceAccount:`, `oauth2:`)별 호출 건수, 점유율(%) 및 상위 호출 메서드(`GenerateContent`, `StreamGenerateContent`)를 집계한다.

### FR-03: 이상 자격 증명 차단 처방 및 콘솔 조치 가이드 생성
- **연관 BR**: `BR-03`
- **구현 상세**: 80% 이상 트래픽이 집중된 유출 의심 자격 증명을 식별하고, API 키 삭제/제한 CLI 명령어와 Google Cloud Console 자격 증명 및 서비스 계정 관리 Bare URL을 출력한다.

### FR-04: 가상 실행(`--dry-run`) 시뮬레이션 스모크 모드
- **연관 BR**: `BR-04`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 Cloud Monitoring API 호출을 우회하고 내장된 148,250건 시뮬레이션 시계열 데이터로 1초 내에 전체 진단 절차를 검증한다.

### FR-05: 마크다운 진단 리포트(`report.md`) 자동 생성
- **연관 BR**: `BR-05`
- **구현 상세**: 자격 증명별 호출 점유율 표, 상위 메서드 분포, 차단 처방 명령어 및 조치 체크리스트를 표준 마크다운 형식의 `report.md`로 자동 저장 및 덮어쓴다.

### FR-06: 재발 방지 리소스 4대 표준 라벨 주입
- **연관 BR**: `BR-06`
- **구현 상세**: 예산 알림 및 로깅 리소스 생성 안내 명령어에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-billing-spike`, `env=sample`, `created-by=customer-engineer`) 플래그를 누락 없이 포함한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 분석 대상 GCP 프로젝트 ID | `-p`/`--project` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `LOOKBACK_DAYS` | 시계열 지표 조회 기간(일) | `-d`/`--days` > `.env` > 기본값 `90` |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

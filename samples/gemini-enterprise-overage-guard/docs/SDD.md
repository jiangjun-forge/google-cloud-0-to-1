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

# 시스템 설계서 (SDD): Gemini Enterprise 추가 과금 방어 및 비인가 API 호출 차단 가드 (gemini-enterprise-overage-guard)

본 문서는 `gemini-enterprise-overage-guard`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, FinOps 보안 경계 및 환경 변수 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Organization Interaction"]
        User["일반 임직원 (Google AI Studio 접근 시도)"]
        SubAdmin["계열사 / 부서 중간 관리자"]
        FinOps["전사 FinOps / CISO 관리자"] -->|"1. 과금 리스크 감사 실행"| CLI["진단 컨트롤러<br/>(diagnose.py)"]
    end

    subgraph Layer2["Layer 2: Security Policy & Billing Boundary"]
        OrgPolicy{"조직 정책 제약 조건<br/>(constraints/gcp.restrictServiceUsage)"}
        BillingRBAC{"결제 계정 IAM 역할<br/>(Billing Account User 제한)"}
        OverageToggle{"GE Admin 콘솔 설정<br/>(Overage Toggle OFF)"}
    end

    subgraph Layer3["Layer 3: Hosting Runtime & Diagnostic Engine"]
        Engine["비용 누수 진단 엔진<br/>(쿼터 소진율 및 API 활성 여부 교차 실사)"]
        FixGen["4단계 안심 방어 처방 생성기<br/>(조직 정책 및 RBAC 회수 명령어)"]
        Engine --> FixGen
    end

    subgraph Layer4["Layer 4: Target Backend Infrastructure"]
        BillingSvc["Cloud Billing API<br/>(결제 계정 IAM 정책)"]
        GenLangAPI["Generative Language API<br/>(Google AI Studio 백엔드)"]
        GEApp["Gemini Enterprise app<br/>(정액제 라이선스 풀)"]
    end

    User -.->|"유료 API 키 발급 시도"| OrgPolicy
    OrgPolicy -->|"apikeys 차단"| GenLangAPI
    SubAdmin -.->|"임의 프로젝트 생성 시도"| BillingRBAC
    BillingRBAC -->|"결제 계정 연결 통제"| BillingSvc
    GEApp -->|"풀링 쿼터 한도 통제"| OverageToggle

    CLI -->|"2. 결제 RBAC 실사"| BillingSvc
    CLI -->|"3. 조직 정책 실사"| OrgPolicy
    CLI -->|"4. API 활성 상태 실사"| GenLangAPI
    FixGen -->|"5. 4단계 완결 처방 출력"| FinOps

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class User,SubAdmin,FinOps,CLI portal;
    class OrgPolicy,BillingRBAC,OverageToggle security;
    class Engine,FixGen runtime;
    class BillingSvc,GenLangAPI,GEApp backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor FinOps as CISO / FinOps 관리자
    participant CLI as 진단 CLI (diagnose.py)
    participant Billing as Cloud Billing API (RBAC)
    participant OrgPol as Cloud Resource Manager (조직 정책)
    participant SvcUsage as Service Usage API (API 활성)
    participant GEEngine as Discovery Engine (GE App 설정)

    FinOps->>CLI: python diagnose.py --project-id PROJ_ID

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: Gemini Enterprise 일일 풀링 쿼터 및 Overage 설정 실사
    CLI->>GEEngine: getEngine(PROJ_ID)
    GEEngine-->>CLI: overageSettings (Toggle ON/OFF 상태) 반환
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 조직 정책 기반 API 키 및 비인가 서비스 차단 검증
    CLI->>OrgPol: getEffectiveOrgPolicy(constraints/gcp.restrictServiceUsage)
    OrgPol-->>CLI: apikeys.googleapis.com 제한 상태 반환
    CLI->>SvcUsage: getService(generativelanguage.googleapis.com)
    SvcUsage-->>CLI: Google AI Studio 백엔드 활성화 여부 반환
    end

    rect rgb(255, 245, 240)
    note right of CLI: 3단계: 계열사 위임 관리자 결제 권한(Billing RBAC) 실사
    CLI->>Billing: getIamPolicy(billingAccounts/ACCOUNT_ID)
    Billing-->>CLI: roles/billing.admin 및 roles/billing.user 바인딩 명단 반환
    end

    CLI->>CLI: 4대 핵심 기둥 판정(PASS/WARN/FAIL) 및 4단계 안심 방어 처방 합성
    CLI-->>FinOps: 종합 과금 방어 매트릭스 표 및 report.md 생성
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **4대 과금 누수 경로 교차 감사**: Gemini Enterprise 일일 풀링 쿼터 및 Overage 토글 상태, 조직 정책(`constraints/gcp.restrictServiceUsage`)의 `apikeys.googleapis.com` 제한 여부, `generativelanguage.googleapis.com` 비활성화 상태, 계열사 관리자 Billing RBAC(`roles/billing.admin`, `roles/billing.user`) 과다 부여를 통합 진단한다.
- **정상 업무 무영향 검증**: 차단 정책 적용 후에도 Gemini Enterprise 웹 앱, NotebookLM Enterprise, Antigravity(Google OAuth 라이선스 모드)는 정상 동작하며, 의도된 종량제 섀도우 과금 경로만 정밀 차단한다.

### 보안 경계 및 최소 권한 설계
- **읽기 전용 FinOps 감사**: 진단 실행기는 `roles/billing.viewer`, `roles/orgpolicy.policyViewer`, `roles/serviceusage.serviceUsageViewer`, `roles/monitoring.viewer` 읽기 전용 권한만 사용하며, 조직 정책 변경 및 서비스 비활성화는 관리자가 처방 명령을 검토 후 직접 실행한다.
- **계열사 OU 최소 권한 격리**: 계열사 IT 관리자에게는 최고 관리자나 결제 권한 대신 Cloud Identity 조직 단위(OU) 한정 맞춤 역할과 사전 프로비저닝 프로젝트의 `roles/viewer`만 부여하도록 처방한다.

### 회복 탄력성 및 가상 실행 설계
- **결정론적 가상 실행 (`--dry-run`)**: 실제 Cloud Billing 및 조직 정책 API 호출 없이 `sample-project-id`와 모의 과금 데이터를 기반으로 4단계 방어 진단 및 `--json` 출력을 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 4개 읽기 전용 역할(`roles/billing.viewer`, `roles/orgpolicy.policyViewer`, `roles/serviceusage.serviceUsageViewer`, `roles/monitoring.viewer`)만을 요구하며 조직 정책이나 서비스를 자동 변경하지 않는다.
- **NFR-02 (크로스 플랫폼 단일 실행 및 비대화형 호환성)**: 쉘 래퍼 종속성 없이 `python diagnose.py` 직접 실행으로 동작하며 비대화형 파이프 환경에서도 입력 대기 없이 종료한다.
- **NFR-03 (결정론적 가상 실행 및 민감 정보 비식별화)**: `--dry-run` 모드에서 실제 결제 계정 및 프로젝트 노출을 막기 위해 `sample-project-id`와 `012345-6789AB-CDEF01` 가명을 강제한다.
- **NFR-04 (기본 리전 및 Bare URL 규약 준수)**: 모든 외부 콘솔 및 문서 링크는 Bare URL 괄호 병기 원칙을 준수하며, 일반 인프라 리소스 가이드에 `asia-northeast3` 표준을 적용한다.

### 4대 표준 라벨링 정책
- **필수 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-overage-guard`, `env=sample`, `created-by=customer-engineer`

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (GE Overage 및 일일 쿼터 분석) | **FR-01** (GE Overage 토글, 일일 쿼터 및 Spend Cap 분석) | `diagnose.py` |
| **BR-02** (Google AI Studio API 키 발급 차단) | **FR-02** (`restrictServiceUsage` API 키 제한 점검) | `diagnose.py` |
| **BR-03** (Generative Language API 비활성화) | **FR-03** (`generativelanguage.googleapis.com` 활성 점검) | `diagnose.py` |
| **BR-04** (계열사 Billing RBAC 권한 통제) | **FR-04** (결제 계정 IAM 과다 권한 검증) | `diagnose.py` |
| **BR-05** (4단계 복구 명령어 및 `report.md` 생성) | **FR-05** (복구 CLI 합성 및 `report.md` 저장) | `diagnose.py`, `report.md` |
| **BR-06** (자동화 파이프라인용 JSON 출력) | **FR-06** (`--json` 구조화 표준 출력) | `diagnose.py` |
| **BR-07** (예산 알림 및 정책 4대 표준 라벨링) | **FR-07** (예산 알림 및 리소스 4대 표준 라벨 주입) | `diagnose.py`, `report.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (GE Overage 및 일일 쿼터 분석) | **NFR-02** (크로스 플랫폼 단일 실행) |
| **BR-02** (Google AI Studio API 키 발급 차단) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (Generative Language API 비활성화) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-04** (계열사 Billing RBAC 권한 통제) | **NFR-03** (가상 실행 및 비식별화) |
| **BR-05** (4단계 복구 명령어 및 `report.md` 생성) | **NFR-04** (기본 리전 및 Bare URL 규약) |
| **BR-06** (자동화 파이프라인용 JSON 출력) | **NFR-02** (비대화형 호환성) |
| **BR-07** (예산 알림 및 정책 4대 표준 라벨링) | **NFR-04** (기본 리전 및 Bare URL 규약) |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

### FR-01: Gemini Enterprise Overage 토글, 일일 쿼터 및 Spend Cap 분석
- **연관 BR**: `BR-01`
- **구현 상세**: 에디션별 일일 풀링 쿼터 소진율, 월간 지출 상한(`--spend-cap-usd`), 경보 임계치(`--alert-threshold`) 및 Overage Toggle OFF 유지 여부를 평가하여 `PASS`, `WARN`, `FAIL` 등급을 산출한다.

### FR-02: Google AI Studio API 키 발급 차단 조직 정책 점검
- **연관 BR**: `BR-02`
- **구현 상세**: 프로젝트 및 조직 단위 조직 정책(`constraints/gcp.restrictServiceUsage`)에서 `apikeys.googleapis.com` 제한 적용 여부를 검증한다.

### FR-03: Generative Language API 비활성화 점검
- **연관 BR**: `BR-03`
- **구현 상세**: 계열사 프로젝트 내 `generativelanguage.googleapis.com` 활성화 상태를 점검하여 유료 종량제 백엔드 호출 차단 여부를 진단한다.

### FR-04: 계열사 IT 관리자 결제 권한(Billing RBAC) 검증
- **연관 BR**: `BR-04`
- **구현 상세**: 결제 계정 IAM 정책에서 `roles/billing.admin` 및 `roles/billing.user` 과다 부여 여부를 탐지하고 Cloud Identity OU 맞춤 역할을 처방한다.

### FR-05: 4단계 복구 명령어 및 마크다운 리포트(`report.md`) 자동 생성
- **연관 BR**: `BR-05`
- **구현 상세**: 조직 정책 적용, `services disable`, OU 권한 조정 `gcloud` 명령어와 종합 과금 방어 매트릭스를 터미널과 `report.md`에 저장한다.

### FR-06: 자동화 파이프라인용 JSON 구조화 출력
- **연관 BR**: `BR-06`
- **구현 상세**: `--json` 플래그 지정 시 4대 과금 방어 점검 항목, 상태 및 지출 한도 설정을 유효한 UTF-8 JSON 문자열로 표준 출력한다.

### FR-07: 예산 알림 및 조직 정책 리소스 4대 표준 라벨 주입
- **연관 BR**: `BR-07`
- **구현 상세**: Cloud Billing 예산 알림, 조직 정책 태그 및 클라우드 리소스 생성 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-overage-guard`, `env=sample`, `created-by=customer-engineer`)을 필수로 반영한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | `--project-id` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `BILLING_ACCOUNT_ID` | Cloud Billing 계정 ID | `--billing-account-id` 미지정 시 참조, 모의 기본값 `012345-6789AB-CDEF01` |
| `SPEND_CAP_USD` | 월간 오버리지 지출 상한선 (USD) | `--spend-cap-usd` 미지정 시 참조, 기본값 `1000.0` |
| `ALERT_THRESHOLD_PERCENT` | 예산 경보 임계치 백분율 (%) | `--alert-threshold` 미지정 시 참조, 기본값 `80` |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

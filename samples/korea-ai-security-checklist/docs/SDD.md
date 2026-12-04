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

# 시스템 설계서 (SDD): Gemini & Gemini Enterprise 도입을 위한 한국형 AI 보안성 심의 체크리스트 진단기 (korea-ai-security-checklist)

본 문서는 `korea-ai-security-checklist` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 테스트 케이스 및 세부 CLI 호출 옵션 명세는 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: Regulatory & Compliance Ingress (심의 주체)"]
        CISO["사내 정보보호팀 / CISO 보안성 심의"]
        Auditor["금융감독원 / 금융보안원 심의관"]
        ProjectLead["생성형 AI 도입 추진 엔지니어"]
    end

    subgraph Layer2["Layer 2: Policy & Certification Boundary (법적 보안 경계)"]
        NoTraining["구글 공식 CDPA 고객 데이터 비학습 (No-Training)"]
        NoHumanReview["비인가 인적 검토 배제 (No Human Review)"]
        ISO42001["ISO/IEC 42001 & ISO 27001 국제 공인 인증"]
        PerimeterPolicy["VPC-SC 보안 경계 및 서울 리전 엔드포인트 격리"]
    end

    subgraph Layer3["Layer 3: Diagnostic & Assessment Runtime (실사 분석 런타임)"]
        ChecklistEngine["diagnose.py 20대 핵심 보안 체크리스트 실사기"]
        LiveScanner["사내 GCP 프로젝트 실제 기술적 통제 스캐너"]
        ReportOutput["완제품 AI 보안성 심의 소명서 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & Enterprise AI Workloads (대상 인프라)"]
        VertexAI["Vertex AI Gemini API 엔드포인트"]
        GeminiEnterpriseApp["Gemini Enterprise 웹 대화형 포털"]
        CMEK_Audit["Cloud KMS CMEK 키링 및 Cloud Audit Logs"]
    end

    ProjectLead --> ChecklistEngine
    ChecklistEngine --> NoTraining
    ChecklistEngine --> NoHumanReview
    ChecklistEngine --> ISO42001
    ChecklistEngine --> PerimeterPolicy
    ChecklistEngine --> LiveScanner
    LiveScanner --> VertexAI
    LiveScanner --> GeminiEnterpriseApp
    LiveScanner --> CMEK_Audit
    ChecklistEngine --> ReportOutput
    ReportOutput --> CISO
    ReportOutput --> Auditor
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Engineer as AI 추진 엔지니어 / SecOps
    actor CISO as 사내 정보보호팀 / CISO
    participant CLI as 진단 CLI (diagnose.py)
    participant Catalog as 구글 공식 약관/인증 카탈로그
    participant GCP as 사내 GCP 인프라 (ResourceManager/Logging/KMS)
    participant Report as 소명서 생성기 (report.md)

    Engineer->>CLI: python diagnose.py --dry-run

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 구글 공식 약관 및 공인 인증 결합
    CLI->>Catalog: load_checklist_catalog() (SEC-01 ~ SEC-20)
    Catalog-->>CLI: CDPA No-Training 약관, ISO 42001 인증 증적 URL 매핑
    end

    rect rgb(245, 240, 255)
    note right of GCP: 2단계: 사내 GCP 프로젝트 실제 기술 통제 감사
    CLI->>GCP: orgPolicies.list() (리전 제한 및 서비스 계정 키 정책)
    CLI->>GCP: logging.sinks.list() (감사 로그 및 BigQuery 내보내기)
    CLI->>GCP: kms.keyRings.list() (CMEK 암호화 키 관리)
    GCP-->>CLI: LiveTelemetry (실측 보안 설정 증적)
    CLI->>CLI: 20대 항목별 PASS / PARTIAL / WARN 판정
    end

    rect rgb(255, 245, 240)
    note right of Report: 3단계: CISO 제출용 완제품 소명서 생성
    CLI->>Report: generate_markdown_report()
    Report-->>Engineer: 20대 조견표 및 report.md 생성
    Engineer->>CISO: 완제품 소명서 제출 및 심의 통과
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- **정책 증적과 실측 기술 통제의 결합**: CDPA 고객 데이터 비학습(No-Training), 인적 검토 배제(No Human Review), ISO/IEC 42001 인증 등 API로 직접 조회할 수 없는 약관 항목과 사내 GCP 프로젝트의 실제 기술 통제(조직 정책, Cloud KMS CMEK, Cloud Audit Logs)를 단일 20대 체크리스트로 통합 평가한다. 상세 20대 문항 및 법적 근거는 [CHECKLIST.md](CHECKLIST.md)를 단일 진실 공급원(SSOT)으로 참조한다.
- **읽기 전용 보안 경계 (Read-Only Security Boundary)**: 진단 스크립트는 대상 프로젝트의 리소스를 생성, 수정, 삭제하지 않으며 최소 조회 권한(`roles/resourcemanager.organizationViewer`, `roles/logging.viewer`, `roles/cloudkms.viewer`)만으로 동작한다.
- **폴백 및 가상 실행 복원력 (Fallback & Dry-Run Resilience)**: `--dry-run` 플래그 실행 시 외부 GCP API 호출 없이 내장 모의 데이터를 사용하여 오프라인 환경이나 권한 부여 전 단계에서도 1초 이내에 완제품 소명서(`report.md`) 형식을 검증할 수 있다. API 조회 타임아웃 또는 권한 부족 시 해당 항목을 `WARN` 또는 `PARTIAL` 상태로 격리 판정하여 전체 진단의 중단을 방지한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

### 비기능적 기술 요구 사항 (NFR)

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **최소 IAM 권한 준수** | 본 도구는 읽기 전용 진단 스크립트로서 자원을 변경하지 않으며, 최소 조회 권한(`roles/resourcemanager.organizationViewer`, `roles/logging.viewer`, `roles/cloudkms.viewer`)만을 요구한다. |
| **NFR-02** | **가상 실행 모드 (`--dry-run`)** | 실제 GCP 프로젝트 연결 없이도 1초 만에 20대 전 항목 완제품 소명서가 즉시 생성되어 오프라인 및 CI/CD 비대화형 환경에서도 활용할 수 있도록 한다. |
| **NFR-03** | **민감 정보 비식별화 및 보안 규약** | 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며(가명 `sample-project-id` 사용), 모든 외부 참조 링크는 Bare URL 괄호 병기 `( https://... )` 원칙을 준수한다. |
| **NFR-04** | **리포트 절대 경로 저장 보장** | 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다. |

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: 보안 심의 통제 대상 GCP 리소스(Cloud Storage 버킷, BigQuery 데이터셋, Cloud KMS 키링, Cloud Run 서비스 등) 배포 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=korea-ai-security-checklist`
  - `env=sample`
  - `created-by=customer-engineer`
- **기본 리전 정책**: 일반 GCP 보안 인프라 리소스(Cloud KMS, Cloud Storage, BigQuery 등)의 기본 점검 및 배포 리전은 대한민국 서울 리전(`asia-northeast3`)을 적용하며, Gemini API 글로벌 엔드포인트 정책 검증 시 `global` 라우팅과의 데이터 레지던시 경계를 구분하여 판정한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 요구 사항 (`FR-*`) | SDD 비기능 요구 사항 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (20대 핵심 보안 심의 카탈로그 표준화) | **FR-01** (20대 핵심 보안 체크리스트 카탈로그 내장) | **NFR-03** (민감 정보 비식별화 및 보안 규약) | `diagnose.py` (`CHECKLIST_ITEMS`), `docs/CHECKLIST.md` |
| **BR-02** (구글 공식 약관 및 인증 소명 결합) | **FR-02** (공식 정책 및 인증 소명 자동 결합) | **NFR-03** (Bare URL 원칙 준수) | `diagnose.py` (`load_catalog`) |
| **BR-03** (사내 GCP 인프라 기술 통제 실측 감사) | **FR-03** (실시간 GCP 리소스 보안 감사) | **NFR-01** (최소 IAM 권한 준수) | `diagnose.py` (`audit_live_infrastructure`) |
| **BR-04** (CISO 제출용 완제품 소명서 생성) | **FR-04** (CISO 제출용 완제품 소명서 생성) | **NFR-02**, **NFR-04** (가상 실행 및 절대 경로 저장) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | **NFR-03** (보안 규약 준수) | `README.md`, `diagnose.py` |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **20대 핵심 보안 체크리스트 카탈로그 내장** | AI 거버넌스(4문항), 데이터 주권(2문항), 암호화(2문항), 네트워크 및 접근 통제(3문항), 감사 로깅 및 보존(3문항), AI 안전 및 개인 정보(2문항), 공급망 및 라이프사이클(4문항) 등 총 20개 문항을 정규화한다. 상세 체크리스트 정의 및 법적 소명 매핑은 `docs/CHECKLIST.md`를 표준 단일 진실 공급원(SSOT)으로 삼는다. |
| **FR-02** | **BR-02** | **공식 정책 및 인증 소명 자동 결합** | ISO/IEC 42001, No-Training, No-Human-Review 등 기술적으로 직접 쿼리하기 어려운 정책적 항목에 대해 구글 공식 보안 약관(CDPA) URL과 공인 소명 문구를 자동으로 정합 매핑한다. |
| **FR-03** | **BR-03** | **실시간 GCP 리소스 보안 감사** | `gcloud resource-manager org-policies list` 명령 등을 통해 핵심 보안 조직 정책, 리전 엔드포인트 격리, Cloud KMS CMEK 및 Cloud Audit Logs 활성화 상태를 실시간 대조하여 `PASS`, `PARTIAL`, `WARN` 판정을 내린다. |
| **FR-04** | **BR-04** | **CISO 제출용 완제품 소명서 (`report.md`) 생성** | 터미널 출력과 함께 표 서식의 마크다운 소명서(`report.md`)를 자동 생성(덮어쓰기)하여 즉시 사내 결재 및 제출 증적으로 활용할 수 있도록 지원한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 라벨링 적용** | 보안 심의 통제 대상 리소스 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=korea-ai-security-checklist`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다. |

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `REGION` | 기술 통제 점검 대상 인프라 리전 | `asia-northeast3` |
| `TARGET_SERVICE` | 심의 대상 서비스 범위 (`all`, `gemini-api`, `gemini-enterprise`) | `all` |
| `AUDIT_BUCKET` | 감사 로그 적재 및 보존 상태 확인용 Cloud Storage 버킷 이름 | 미지정 시 프로젝트 내 자동 탐지 또는 모의 값 적용 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값 (asia-northeast3)` (세부 CLI 플래그 전체 명세는 [테스트 설계서 (TDD)](TDD.md)를 참고한다.)

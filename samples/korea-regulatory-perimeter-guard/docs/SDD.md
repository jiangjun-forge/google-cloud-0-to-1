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

# 시스템 설계서 (SDD): 혁신 금융 서비스 규제 준수 보안 경계 진단 가이드 (korea-regulatory-perimeter-guard)

본 문서는 `korea-regulatory-perimeter-guard` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 금융권 규제 보안 경계 설계 원리, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~`FR-10`) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 테스트 케이스 및 세부 CLI 호출 옵션 명세는 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1 ["Layer 1: User & Interface Layer"]
        Auditor["금융보안팀 / CISO / 금융감독원 감사관"]
        CLI["FSI 규제 진단 컨트롤러<br/>(diagnose.py)"]
        Auditor --> CLI
    end

    subgraph Layer2 ["Layer 2: Security & Regulatory Boundary"]
        VPCSC["VPC Service Controls 경계<br/>(논리적 망 분리 및 RAG 격리)"]
        OrgPolicy["서비스 계정 키 발급 차단<br/>(constraints/iam.disableServiceAccountKeyCreation)"]
        SSLPolicy["전송 구간 암호화 정책<br/>(TLS 1.2+ Restricted 프로필)"]
        CLI --> VPCSC
        CLI --> OrgPolicy
        CLI --> SSLPolicy
    end

    subgraph Layer3 ["Layer 3: Diagnostic & Guardrail Engine"]
        FSIEngine["9대 금융 규제 평가기<br/>(전자금융감독규정 및 신용정보법 판정)"]
        ModelArmor["AI 안전 가드레일<br/>(Model Armor 및 SDP 가명 처리)"]
        Remediator["선언적 복구 스크립트 도출기<br/>(gcloud 정규 복구 명령어 합성)"]
        CLI --> FSIEngine
        FSIEngine --> ModelArmor
        FSIEngine --> Remediator
    end

    subgraph Layer4 ["Layer 4: Target Backend & FSI Storage Fabric"]
        GCSLock["Cloud Storage 불변 보존<br/>(5년 보존 정책 및 Bucket Lock)"]
        KMSCMEK["Cloud KMS 금융 CMEK<br/>(서울 리전 HSM 암호화 키)"]
        VertexAudit["Vertex AI 감사 추적<br/>(DATA_READ, DATA_WRITE 전체 수집)"]
        FSIEngine --> GCSLock
        FSIEngine --> KMSCMEK
        FSIEngine --> VertexAudit
    end
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Auditor as 금융보안팀 / CISO / 감사관
    participant CLI as CLI 컨트롤러 (diagnose.py)
    participant VPCSC as Access Context Manager API
    participant Storage as Cloud Storage API
    participant KMS as Cloud KMS API
    participant IAM as Cloud Resource Manager API
    participant Compute as Compute Engine API
    participant Security as Model Armor & SDP API

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 9대 핵심 금융 규제 전수 비파괴 실사
    Auditor->>CLI: python diagnose.py --project $PROJECT_ID
    par 1. 논리적 망 분리 & RAG 격리
        CLI->>VPCSC: getServicePerimeter(perimeter_name)
        VPCSC-->>CLI: 서비스 경계 및 보호 리소스 상태
    and 2. 스토리지 5년 불변 보존
        CLI->>Storage: getBucket(audit_bucket)
        Storage-->>CLI: retentionPolicy (157,680,000s) 및 locked 여부
    and 3. CMEK 전면 적용
        CLI->>KMS: getCryptoKey(asia-northeast3)
        KMS-->>CLI: 키 알고리즘 및 자동 순환 상태
    and 4. Vertex AI 데이터 접근 감사
        CLI->>IAM: getIamPolicy(auditConfigs)
        IAM-->>CLI: DATA_READ, DATA_WRITE 전체 활성화 여부
    and 5. SA 키 발급 차단 & SSL 정책
        CLI->>Compute: getSslPolicy(ssl_policy_name)
        Compute-->>CLI: minTlsVersion: TLS_1_2 확인
    and 6. AI 가명화 및 프롬프트 살균
        CLI->>Security: getTemplate(model_armor_template)
        Security-->>CLI: PII 마스킹 및 인젝션 필터 활성화 여부
    end
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 갭 분석 및 선언적 복구 처방 도출
    CLI->>CLI: 9대 기둥별 PASS/FAIL 판정 및 FSI 준수 종합 매트릭스 산출
    CLI->>CLI: 결격 항목별 표준 gcloud 복구 명령어 합성
    CLI-->>Auditor: FSI 소명 리포트 (report.md) 생성 및 화면 브리핑
    Auditor-->>Auditor: 금융감독원/금융보안원 보안성 심의 증적 확보
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- **전자금융감독규정 및 신용정보법 9대 통제 자동 감사**: 논리적 망 분리(VPC-SC), 5년 불변 보존(Cloud Storage Bucket Lock), 서울 리전 CMEK, 데이터 접근 감사 로그(`DATA_READ`, `DATA_WRITE`), Model Armor 및 SDP 가명 처리, 서비스 계정 키 발급 차단, TLS 1.2+ 전송 암호화를 단일 읽기 전용 스캔으로 검증한다.
- **최소 IAM 권한 경계 (Least-Privilege IAM Matrix)**:
  - `roles/accesscontextmanager.reader`: `accesscontextmanager.perimeters.list`
  - `roles/compute.viewer`: `compute.sslPolicies.list`
  - `roles/dlp.inspectTemplatesReader`: `dlp.inspectTemplates.list`
  - `roles/logging.viewer`: `logging.views.access`
  - `roles/orgpolicy.policyViewer`: `orgpolicy.policies.get`, `orgpolicy.policies.list`
  - `roles/storage.admin`: `storage.buckets.get`, `storage.buckets.getIamPolicy`
- **Fail-Safe 복원력 및 CI/CD 게이트**: `run_gcloud_json` 래퍼가 API 오류나 타임아웃을 개별 항목에서 격리하여 전체 9대 항목 진단을 끝까지 수행한다. `--fail-on-violation` 플래그 결합 시 `FAIL` 항목 존재 시 종료 코드 `1`을 반환하여 배포 파이프라인 차단 게이트로 활용할 수 있다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

### 비기능적 기술 요구 사항 (NFR)

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **비파괴성 및 안전성 확보** | 모든 GCP 호출을 읽기 전용(`describe`, `list`, `get`)으로 제한하여 운영 리소스 변경 없이 안전성을 확보한다. |
| **NFR-02** | **모의 실행 (`--dry-run`) 및 복원력** | 외부 네트워크 의존성 없이 `python diagnose.py --dry-run`으로 9대 항목을 즉시 시뮬레이션하며, 비대화형 환경에서 입력 대기(Hang)를 방지한다. |
| **NFR-03** | **실행 성능** | 전체 9개 항목의 실측 검사를 지연 없이 완료할 수 있도록 경량 `gcloud` CLI JSON 호출로 최적화한다. |
| **NFR-04** | **민감 정보 비식별화** | 실제 사내 사명, 프로젝트 ID, 내부 도메인 등의 하드코딩을 배제하고 가명(`sample-project-id`, `example-fsi-corp`) 및 Bare URL `( https://... )` 원칙을 준수한다. |
| **NFR-05** | **리포트 절대 경로 저장 보장** | 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다. |

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: 혁신 금융 서비스 통제 대상 GCP 리소스(Cloud Storage 버킷, Cloud KMS 키링, SSL 정책 등) 배포 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=korea-regulatory-perimeter-guard`
  - `env=sample`
  - `created-by=customer-engineer`
- **기본 리전 정책**: 금융 데이터 국내 보관 및 CMEK 격리 요건 준수를 위해 기본 점검 및 배포 리전은 대한민국 서울 리전(`asia-northeast3`)으로 고정한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 요구 사항 (`FR-*`) | SDD 비기능 요구 사항 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (논리적 망 분리) | **FR-01** (VPC-SC 보안 경계 내 Vertex AI 보호) | **NFR-01** (비파괴성 및 안전성) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-02** (외부망 격리) | **FR-02** (VPC-SC 내부 실시간 웹 검색 격리) | **NFR-01** (비파괴성 및 안전성) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-03** (전자기록 보존) | **FR-03** (Cloud Storage 5년 Bucket Lock 및 보존) | **NFR-03** (실행 성능) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-04** (데이터 암호화) | **FR-04** (고객 관리 암호화 키 CMEK 전면 적용) | **NFR-03** (실행 성능) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-05** (감사 추적) | **FR-05** (데이터 접근 감사 로그 `DATA_READ`/`DATA_WRITE`) | **NFR-01** (비파괴 스캔) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-06** (AI 모델 안전성) | **FR-06** (Model Armor 실시간 프롬프트 인젝션 방어) | **NFR-02** (고가용성 및 복원력) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-07** (개인 신용 정보 보호) | **FR-07** (SDP 개인 신용 정보 가명 처리 템플릿) | **NFR-04** (민감 정보 비식별화) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-08** (자격 증명 유출 차단) | **FR-08** (서비스 계정 키 발급 차단 및 WIF 강제) | **NFR-01** (안전성 보장) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-09** (전송 구간 암호화) | **FR-09** (전송 구간 고강도 암호화 TLS 1.2+ 강제) | **NFR-02** (보안 통제) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-10** (사내 거버넌스 4대 필수 라벨링) | **FR-10** (사내 거버넌스 4대 필수 라벨링 적용) | **NFR-04**, **NFR-05** (거버넌스 및 절대 경로 저장) | `README.md`, `diagnose.py`, `report.md` |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: VPC-SC 보안 경계
- **연관 BR**: `BR-01`
- **실행 명령어**: `gcloud access-context-manager perimeters list --format=json`
- **판정 알고리즘**: 프로젝트가 포함된 서비스 경계의 `restrictedServices`에 `aiplatform.googleapis.com`이 포함되어 있으면 `PASS`, 아니면 `FAIL`.

### FR-02: 웹 검색 Grounding 격리
- **연관 BR**: `BR-02`
- **실행 명령어**: 아키텍처 정적 분석
- **판정 알고리즘**: VPC-SC 내부에서 외부 검색 도구 호출 시 Egress 차단 위험을 경고하고 DMZ 프로젝트 분리 구조를 `WARN`으로 권고.

### FR-03: Cloud Storage 5년 보존
- **연관 BR**: `BR-03`
- **실행 명령어**: `gcloud storage buckets describe gs://<BUCKET> --format=json`
- **판정 알고리즘**: `retention_policy.retention_period >= 157680000` (5년) 및 `is_locked == true`이면 `PASS`, 잠금 미설정 시 `WARN`, 미달 시 `FAIL`.

### FR-04: 자체 관리 암호화 키(CMEK)
- **연관 BR**: `BR-04`
- **실행 명령어**: `gcloud storage buckets describe gs://<BUCKET> --format=json`
- **판정 알고리즘**: `encryption.default_kms_key_name`이 활성 Cloud KMS 키와 일치하면 `PASS`, Google 기본 키면 `FAIL`.

### FR-05: 데이터 접근 감사 로그
- **연관 BR**: `BR-05`
- **실행 명령어**: `gcloud projects get-iam-policy <PROJECT> --format=json`
- **판정 알고리즘**: `auditConfigs` 내 `allServices` 또는 `aiplatform.googleapis.com`에 `DATA_READ`와 `DATA_WRITE`가 모두 포함되면 `PASS`, 아니면 `FAIL`.

### FR-06: Model Armor 가드레일
- **연관 BR**: `BR-06`
- **실행 명령어**: `gcloud beta model-armor templates list --location=<LOC> --format=json`
- **판정 알고리즘**: 대상 리전에 활성화된 Model Armor 템플릿이 1개 이상 존재하면 `PASS`, 없으면 `FAIL`.

### FR-07: SDP 가명 처리 템플릿
- **연관 BR**: `BR-07`
- **실행 명령어**: `gcloud dlp inspect-templates list --location=<LOC> --format=json`
- **판정 알고리즘**: 대상 리전에 Sensitive Data Protection 검사 템플릿이 존재하면 `PASS`, 없으면 `WARN`.

### FR-08: 서비스 계정 키 발급 차단
- **연관 BR**: `BR-08`
- **실행 명령어**: `gcloud resource-manager org-policies describe constraints/iam.disableServiceAccountKeyCreation --project=<PROJECT> --format=json`
- **판정 알고리즘**: 정책 규칙의 `spec.rules`에 `enforce: true`가 설정되어 있으면 `PASS`, 아니면 `FAIL`.

### FR-09: 전송 구간 TLS 1.2+ 암호화
- **연관 BR**: `BR-09`
- **실행 명령어**: `gcloud compute ssl-policies list --project=<PROJECT> --format=json`
- **판정 알고리즘**: `minTlsVersion`이 `TLS_1_2` 또는 `TLS_1_3`인 커스텀 SSL 정책이 식별되면 `PASS`, 없으면 `WARN`.

### FR-10: 사내 거버넌스 4대 필수 라벨링
- **연관 BR**: `BR-10`
- **실행 명령어**: 리소스 생성 및 점검 시 4대 표준 라벨 주입 검증
- **판정 알고리즘**: 혁신 금융 서비스 통제 리소스 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=korea-regulatory-perimeter-guard`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

### 핵심 컴포넌트 구성
- `parse_args`: 7개 CLI 인자 및 환경 변수 계층형 파싱.
- `run_gcloud_json`: `subprocess.run(..., capture_output=True, text=True, check=True)` 기반 Fail-Safe JSON 파서.
- `print_report`: 9대 항목 `[PASS]`/`[WARN]`/`[FAIL]` 분류, `report.md` 덮어쓰기 저장 및 `--fail-on-violation` 종료 코드 제어.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `LOCATION` | 금융 보안 경계 및 암호화 키 점검 리전 | `asia-northeast3` |
| `AUDIT_BUCKET_NAME` | 5년 불변 보존(Bucket Lock) 점검 대상 버킷 이름 | 미지정 시 프로젝트 내 버킷 자동 탐지 또는 대화형 선택 |
| `KMS_KEY_NAME` | CMEK 바인딩 검증용 Cloud KMS 키 리소스 경로 | 미지정 시 대상 리전 키링 내 활성 키 자동 탐지 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값 (asia-northeast3)` (세부 CLI 플래그 전체 명세는 [테스트 설계서 (TDD)](TDD.md)를 참고한다.)

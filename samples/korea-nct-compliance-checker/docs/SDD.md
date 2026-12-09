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

# 시스템 설계서 (SDD): 국가 핵심 기술(NCT) 생성형 AI 보안 통제 및 데이터 주권 진단기 (korea-nct-compliance-checker)

본 문서는 `korea-nct-compliance-checker` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 보안 경계 설계 원리, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~`FR-08`) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 테스트 케이스 및 세부 CLI 호출 옵션 명세는 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1 ["Layer 1: User & Interface Layer"]
        Auditor["정보보안팀 / CISO / 컴플라이언스 감사관"]
        CLI["NCT 진단 컨트롤러<br/>(diagnose.py)"]
        Auditor --> CLI
    end

    subgraph Layer2 ["Layer 2: Security & Governance Boundary"]
        OrgLoc["리소스 위치 조직 정책<br/>(gcp.resourceLocations: asia-northeast3)"]
        OrgDomain["사외/외국 계정 공유 차단<br/>(iam.allowedPolicyMemberDomains)"]
        IAMDeny["사외 RAG 유출 차단<br/>(IAM Deny: aiplatform.indexes)"]
        AccessAppr["클라우드 사업자 접근 통제<br/>(Access Approval 사전 승인)"]
        CLI --> OrgLoc
        CLI --> OrgDomain
        CLI --> IAMDeny
        CLI --> AccessAppr
    end

    subgraph Layer3 ["Layer 3: Diagnostic & Evaluation Runtime"]
        AuditEngine["7대 핵심 기술 통제 평가기<br/>(산업기술보호법 및 산자부 기준 판정)"]
        Remediator["선언적 복구 스크립트 도출기<br/>(gcloud 정규 복구 명령어 합성)"]
        CLI --> AuditEngine
        AuditEngine --> Remediator
    end

    subgraph Layer4 ["Layer 4: Target Backend & Sovereign Fabric"]
        SeoulVertex["Vertex AI 서울 엔드포인트<br/>(asia-northeast3 온소일 격리)"]
        SeoulKMS["Cloud KMS CMEK 키링<br/>(국내 보관 암호화 키)"]
        AuditLogs["Cloud Logging 데이터 접근 감사 로그<br/>(7대 감사 추적 싱크)"]
        AuditEngine --> SeoulVertex
        AuditEngine --> SeoulKMS
        AuditEngine --> AuditLogs
    end
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Auditor as 정보보안팀 / CISO / 감사관
    participant CLI as CLI 컨트롤러 (diagnose.py)
    participant OrgAPI as Org Policy API (위치/도메인)
    participant IAMAPI as Cloud IAM API (Deny 정책)
    participant KMSAPI as Cloud KMS API (CMEK 서울)
    participant VertexAPI as Vertex AI API (온소일 격리)
    participant LogAPI as Cloud Logging API (감사 싱크)
    participant ApprAPI as Access Approval API (CSP 통제)

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 7대 핵심 통제 전수 비파괴 실사
    Auditor->>CLI: python diagnose.py --project $PROJECT_ID
    par 1. 리소스 위치 및 사외 도메인 통제
        CLI->>OrgAPI: getEffectivePolicy(gcp.resourceLocations & allowedPolicyMemberDomains)
        OrgAPI-->>CLI: 서울 리전 강제 및 도메인 바운딩 상태
    and 2. 사외 RAG 유출 차단
        CLI->>IAMAPI: listDenyPolicies(aiplatform.googleapis.com)
        IAMAPI-->>CLI: IAM Deny 규칙 존재 여부
    and 3. CMEK 암호화 키 주권
        CLI->>KMSAPI: listCryptoKeys(asia-northeast3)
        KMSAPI-->>CLI: 키 순환 및 암호화 알고리즘
    and 4. Vertex AI 엔드포인트 격리
        CLI->>VertexAPI: getEndpoint(asia-northeast3)
        VertexAPI-->>CLI: 서울 리전 서빙 상태
    and 5. 데이터 접근 감사 추적
        CLI->>LogAPI: listSinks & getServiceConfig()
        LogAPI-->>CLI: DATA_READ / DATA_WRITE 로깅 상태
    and 6. 사업자 임의 접근 통제
        CLI->>ApprAPI: getAccessApprovalSettings()
        ApprAPI-->>CLI: 사전 승인 강제 등록 여부
    end
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 갭 분석 및 선언적 복구 처방 도출
    CLI->>CLI: 7대 기둥별 PASS/FAIL 판정 및 컴플라이언스 종합 점수 산출
    CLI->>CLI: 결격 항목 대상 정규 gcloud 복구 명령어 합성
    CLI-->>Auditor: 7대 기둥 인증 매트릭스 표 및 report.md 생성
    Auditor-->>Auditor: 즉시 복구 처방 반영 및 산자부 소명 자료 확보
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- **비파괴적 읽기 전용 실사 (Non-Destructive Read-Only Scan)**: 산업기술보호법 및 산업통상자원부 「국가 핵심 기술 클라우드 컴퓨팅 서비스 이용을 위한 보안 관리 안내서」의 7대 기술적 통제를 `describe`, `list`, `get` 조회 명령으로만 감사하며 운영 인프라에 변경을 가하지 않는다.
- **최소 IAM 권한 경계 (Least-Privilege IAM Matrix)**:
  - `roles/orgpolicy.policyViewer`: `orgpolicy.policies.get`, `orgpolicy.policies.list`
  - `roles/iam.securityReviewer`: `iam.denyPolicies.list`, `iam.denyPolicies.get`
  - `roles/cloudkms.viewer`: `cloudkms.keyRings.list`, `cloudkms.cryptoKeys.list`
  - `roles/logging.viewer`: `logging.sinks.list`
  - `roles/accessapproval.viewer`: `accessapproval.settings.get`
- **Fail-Safe 복원력 및 가상 실행 (`--dry-run`)**: `run_gcloud_json` 서브프로세스 래퍼가 API 비활성화, 권한 부족, 타임아웃 예외를 개별 포획하여 `None`으로 폴백함으로써 나머지 통제 항목의 점검을 중단 없이 완결한다. `--dry-run` 모드에서는 결정론적 가상 감사 데이터를 반환한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

### 비기능적 기술 요구 사항 (NFR)

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **비파괴성 및 안전성 확보** | 모든 점검을 조회 명령으로 제한하여 운영 환경에 영향을 주지 않으며 최소 조회 IAM 역할만 요구한다. |
| **NFR-02** | **모의 실행 (`--dry-run`)** | 외부 네트워크 및 GCP 인증 없이 `python diagnose.py --dry-run`으로 7대 통제 항목을 즉시 시뮬레이션한다. |
| **NFR-03** | **실행 성능** | 7대 핵심 항목의 실사 점검을 지연 없이 완료할 수 있도록 경량 `gcloud` CLI JSON 호출로 최적화한다. |
| **NFR-04** | **민감 정보 비식별화** | 특정 기업의 기밀 및 도메인 정보 하드코딩을 배제하고 가명 템플릿(`sample-project-id`)과 Bare URL `( https://... )` 원칙을 준수한다. |
| **NFR-05** | **리포트 절대 경로 저장 보장** | 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다. |

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: 국가 핵심 기술 통제 대상 GCP 리소스(Cloud KMS 키링, Cloud Storage 버킷 등) 배포 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=korea-nct-compliance-checker`
  - `env=sample`
  - `created-by=customer-engineer`
- **기본 리전 정책**: 물리적 국내 보관 및 추론 격리 요건 준수를 위해 기본 점검 및 배포 리전은 대한민국 서울 리전(`asia-northeast3`)으로 고정한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 요구 사항 (`FR-*`) | SDD 비기능 요구 사항 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (물리적 국내 위치) | **FR-01** (`gcp.resourceLocations` 서울 리전 강제) | **NFR-01** (비파괴성 및 안전성 확보) | `diagnose.py` (`check_resource_locations`) |
| **BR-02** (사외 유출 차단) | **FR-02** (RAG 벡터 인덱스 생성 IAM Deny) | **NFR-01** (비파괴성 및 안전성 확보) | `diagnose.py` (`check_iam_deny_policies`) |
| **BR-03** (이중 암호화 의무) | **FR-03** (Cloud KMS CMEK 이중 암호화 감사) | **NFR-03** (실행 성능) | `diagnose.py` (`check_cmek_keys`) |
| **BR-04** (국내 격리 추론) | **FR-04** (Vertex AI 서울 리전 엔드포인트 격리) | **NFR-02**, **NFR-03** (모의 실행, 실행 성능) | `diagnose.py` (`check_vertex_endpoint`) |
| **BR-05** (감사 추적) | **FR-05** (Cloud Audit Logs 데이터 접근 감사 로깅) | **NFR-01** (비파괴성 및 안전성 확보) | `diagnose.py` (`check_audit_logs`) |
| **BR-06** (외국 기업 배제) | **FR-06** (사외 도메인 차단 조직 정책 감사) | **NFR-04** (민감 정보 비식별화) | `diagnose.py` (`check_allowed_domains`) |
| **BR-07** (제공자 임의 접근 차단) | **FR-07** (Access Approval 및 Transparency 감사) | **NFR-01**, **NFR-02** (안전성, 모의 실행) | `diagnose.py` (`check_access_approval`) |
| **BR-08** (사내 거버넌스 4대 필수 라벨링) | **FR-08** (사내 거버넌스 4대 필수 라벨링 적용) | **NFR-04**, **NFR-05** (비식별화, 절대 경로 저장) | `README.md`, `diagnose.py`, `report.md` |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 물리적 국내 위치
- **연관 BR**: `BR-01`
- **실행 명령어**: `gcloud resource-manager org-policies describe constraints/gcp.resourceLocations --project=<PROJECT> --format=json`
- **판정 알고리즘**: 정책 규칙의 `spec.rules`에 서울 리전(`asia-northeast3`) 허용 제약이 존재하면 `PASS`, 다른 리전 허용 또는 미설정 시 `FAIL`.

### FR-02: RAG 벡터 유출 차단
- **연관 BR**: `BR-02`
- **실행 명령어**: `gcloud iam deny-policies list --attachment-point=cloudresourcemanager.googleapis.com/projects/<PROJECT> --format=json`
- **판정 알고리즘**: 프로젝트에 적용된 IAM Deny 정책 목록이 1개 이상 존재하고 활성화되어 있으면 `PASS`, 미설정 시 `FAIL`.

### FR-03: KMS CMEK 이중 암호화
- **연관 BR**: `BR-03`
- **실행 명령어**: `gcloud kms keyrings list --location=<REGION> --project=<PROJECT> --format=json`
- **판정 알고리즘**: 대상 서울 리전에 활성화된 Cloud KMS 키링 및 암호화 키가 1개 이상 식별되면 `PASS`, 구글 기본 키 사용 시 `FAIL`.

### FR-04: 추론 리전 국소화
- **연관 BR**: `BR-04`
- **실행 명령어**: `gcloud config get-value api_endpoint_overrides/aiplatform`
- **판정 알고리즘**: API 엔드포인트 오버라이드 값이 서울 리전(`asia-northeast3-aiplatform.googleapis.com`)을 가리키면 `PASS`, 기본 글로벌 엔드포인트 참조 가능성 존재 시 `WARN`.

### FR-05: 데이터 접근 감사 로그
- **연관 BR**: `BR-05`
- **실행 명령어**: `gcloud logging sinks list --project=<PROJECT> --format=json`
- **판정 알고리즘**: 구성된 Cloud Logging 싱크가 1개 이상 존재하여 감사 로그 외부 안전 격리 보관이 설정되어 있으면 `PASS`, 없으면 `FAIL`.

### FR-06: 사외 및 외국 계정 배제
- **연관 BR**: `BR-06`
- **실행 명령어**: `gcloud resource-manager org-policies describe constraints/iam.allowedPolicyMemberDomains --project=<PROJECT> --format=json`
- **판정 알고리즘**: 정책 규칙의 `spec.rules`에 사내 승인된 Google Workspace 고객 ID 목록 제약이 설정되어 있으면 `PASS`, 미설정 시 `FAIL`.

### FR-07: CSP 임의 접근 차단
- **연관 BR**: `BR-07`
- **실행 명령어**: `gcloud access-approval settings get --project=<PROJECT> --format=json`
- **판정 알고리즘**: `enrolledServices`에 서비스가 등록되어 Google 엔지니어 접근 시 사전 사내 승인을 강제하면 `PASS`, 미등록 또는 비활성화 시 `WARN`.

### FR-08: 사내 거버넌스 4대 필수 라벨링
- **연관 BR**: `BR-08`
- **실행 명령어**: 리소스 생성 및 점검 시 4대 표준 라벨 주입 검증
- **판정 알고리즘**: 국가 핵심 기술 통제 리소스 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=korea-nct-compliance-checker`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

### 핵심 컴포넌트 구성
- `parse_args`: CLI 인자 파싱 및 환경 변수 폴백 처리.
- `detect_project_id`: CLI, `.env`, `gcloud config` 순으로 프로젝트 ID 확정.
- `run_gcloud_json`: `subprocess.run(..., capture_output=True, text=True, check=True)` 기반 JSON 역직렬화 및 Fail-Safe 예외 격리.
- `inspect_live_environment`: 7대 통제 영역 순차 감사 및 `PASS`/`WARN`/`FAIL` 판정.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `TARGET_REGION` | 물리적 국내 보관 및 추론 점검 리전 | `asia-northeast3` |
| `ORGANIZATION_ID` | 상위 조직 정책 참조용 Google Cloud 조직 ID | 미지정 시 프로젝트 상속 유효 정책(Effective Policy) 조회 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값 (asia-northeast3)` (세부 CLI 플래그 전체 명세는 [테스트 설계서 (TDD)](TDD.md)를 참고한다.)

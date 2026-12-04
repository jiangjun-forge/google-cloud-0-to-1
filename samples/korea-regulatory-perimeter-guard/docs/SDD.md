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

본 문서는 `korea-regulatory-perimeter-guard` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 금융권 규제 보안 경계 설계 원리 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, CLI 상세 옵션 및 기능 구현 명세는 [TDD](TDD.md)를 참고한다.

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
| **NFR-04** | **민감 정보 비식별화** | 실제 고객 사명, 프로젝트 ID, 내부 도메인 등의 하드코딩을 배제하고 가명(`sample-project-id`, `example-fsi-corp`) 및 Bare URL `( https://... )` 원칙을 준수한다. |
| **NFR-05** | **리포트 절대 경로 저장 보장** | 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다. |

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: 혁신 금융 서비스 통제 대상 GCP 리소스(Cloud Storage 버킷, Cloud KMS 키링, SSL 정책 등) 배포 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=korea-regulatory-perimeter-guard`
  - `env=sample`
  - `created-by=customer-engineer`
- **기본 리전 정책**: 금융 데이터 국내 보관 및 CMEK 격리 요건 준수를 위해 기본 점검 및 배포 리전은 대한민국 서울 리전(`asia-northeast3`)으로 고정한다.

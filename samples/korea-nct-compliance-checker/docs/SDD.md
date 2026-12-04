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

본 문서는 `korea-nct-compliance-checker` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 보안 경계 설계 원리 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, CLI 상세 옵션 및 기능 구현 명세는 [TDD](TDD.md)를 참고한다.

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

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

# 시스템 설계서 (SDD): Gemini Enterprise 크로스 조직 커스텀 에이전트 연동 및 조직 정책 진단기 (`gemini-enterprise-agent-resolver`)

본 문서는 Gemini Enterprise 웹 앱 프로젝트와 타 프로젝트 또는 타 조직의 커스텀 에이전트(Agent Engine) 연동 시 발생하는 도메인 제한 공유 조직 정책(DRS) 차단, 서비스 에이전트 IAM 권한 부재, VPC-SC 경계 위반을 교차 진단하는 시스템 아키텍처, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 규약을 정의한다. 비즈니스 배경은 [BRD](BRD.md)에서, 테스트 전략, 테스트 케이스(`FR/NFR -> TC`) 및 세부 CLI 호출 옵션은 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["1. 사용자 인터랙션 계층 (User Interaction)"]
        User["사내 임직원 / 인프라 관리자"] -->|"1. 커스텀 에이전트 호출 / CLI 진단"| GEApp["Gemini Enterprise app<br/>(웹 대화형 포털 /r/agents)"]
        CLI["진단 컨트롤러<br/>(diagnose.py)"]
    end

    subgraph Layer2["2. 보안 및 IAM 경계 (Security & IAM Boundary)"]
        OrgPol{"도메인 제한 공유 검사<br/>(iam.allowedPolicyMemberDomains)"}
        SA["GE 서비스 에이전트<br/>(service-PROJECT_NUM@gcp-sa-discoveryengine.iam)"]
        IAMCheck{"IAM 역할 바인딩<br/>(roles/aiplatform.user)"}
        VPCSC{"VPC-SC 서비스 경계 격리"}
    end

    subgraph Layer3["3. 호스팅 런타임 계층 (Hosting Runtime & Sandbox)"]
        RE["Agent Engine 런타임<br/>(Project B 관리형 gVisor 샌드박스)"]
    end

    subgraph Layer4["4. 대상 백엔드 서비스 계층 (Target Backend Services)"]
        DiscEng["Discovery Engine<br/>(사내 에이전트 카탈로그)"]
        CloudIAM["Cloud IAM & Resource Manager<br/>(조직 정책 및 접근 제어)"]
    end

    GEApp -->|"2. 에이전트 호출 트래픽 인입"| OrgPol
    OrgPol -->|"Cross-Org 허용 검증"| IAMCheck
    SA -.->|"신원 대행"| IAMCheck
    IAMCheck -->|"권한 검증 통과"| VPCSC
    VPCSC -->|"경계 인그레스 허용"| RE
    RE -->|"에이전트 응답 반환"| GEApp

    CLI -->|"정책/권한 비파괴 실시간 실사"| Layer2
    CLI -->|"런타임 식별자 규격 검증"| Layer3
    CLI -->|"메타데이터 상태 교차 분석"| Layer4

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class User,GEApp,CLI portal;
    class OrgPol,SA,IAMCheck,VPCSC security;
    class RE runtime;
    class DiscEng,CloudIAM backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Admin as 인프라 관리자 / 플랫폼 엔지니어
    participant CLI as 진단 CLI (diagnose.py)
    participant CRM as Cloud Resource Manager (조직 정책)
    participant IAM as Cloud IAM API (서비스 에이전트 권한)
    participant AgentEng as Agent Engine (런타임 슬롯)
    participant VPCSC as VPC Service Controls (보안 경계)

    Admin->>CLI: python diagnose.py --ge-project PROJ_A --agent-project PROJ_B

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 프로젝트 식별 및 크로스 조직 도메인 정책 감사
    CLI->>CRM: getAncestry(PROJ_A) & getAncestry(PROJ_B)
    CRM-->>CLI: 양측 부모 조직(Org ID) 반환
    opt 서로 다른 조직(Cross-Org)인 경우
        CLI->>CRM: getOrgPolicy(constraints/iam.allowedPolicyMemberDomains)
        CRM-->>CLI: 도메인 제한 공유 정책 상태 반환
    end
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 서비스 에이전트 권한 및 런타임 식별자 감사
    CLI->>IAM: getIamPolicy(PROJ_B)
    IAM-->>CLI: GE 서비스 에이전트(roles/aiplatform.user) 바인딩 상태 반환
    CLI->>AgentEng: describeReasoningEngine(RESOURCE_NAME)
    AgentEng-->>CLI: Agent Engine 런타임 상태 및 식별자 정합성 반환
    end

    rect rgb(255, 245, 240)
    note right of CLI: 3단계: VPC-SC 서비스 경계 격리 상태 감사
    CLI->>VPCSC: getAccessPerimeter(PROJ_B)
    VPCSC-->>CLI: 서비스 경계 및 인그레스 규칙 반환
    end

    CLI->>CLI: 4대 핵심 기둥 진단 판정(PASS/WARN/CRITICAL) 및 원클릭 복구 명령 합성
    CLI-->>Admin: 종합 진단 매트릭스 표 및 report.md 생성
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

- **핵심 설계 원리 (Core Design Rationale)**: 멀티 프로젝트 또는 멀티 조직 환경에서 Gemini Enterprise app(Project A)이 커스텀 에이전트(Project B의 Agent Engine)를 호출할 때는 4가지 관문(조직 부모 계보 및 `constraints/iam.allowedPolicyMemberDomains` DRS 정책, `service-[GE_PROJECT_NUM]@gcp-sa-discoveryengine.iam.gserviceaccount.com`의 `roles/aiplatform.user` 바인딩, Agent Engine 리소스 식별자 규격, VPC-SC 인그레스 규칙)이 모두 통과해야 한다. 본 도구는 이 4대 관문을 비파괴 방식으로 일괄 실사하고 복구 명령을 합성한다.
- **보안 및 최소 권한 경계**: 진단 CLI는 읽기 전용 권한(`roles/iam.securityReviewer`, `roles/orgpolicy.policyViewer`, `roles/aiplatform.viewer`)만 요구하며, IAM 바인딩 추가 및 조직 정책 예외 적용은 보안 관리자가 승인 후 실행하도록 분리한다.
- **복원력 및 폴백 설계**: `--dry-run` 모드에서 외부 GCP API 호출 없이 Cross-Org 시뮬레이션 데이터(`sample-ge-project`, `sample-agent-project`)로 1초 이내에 진단을 검증한다. 비대화형 환경(`not sys.stdin.isatty()`)에서도 입력 대기 없이 기본 후보를 자동 적용한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **최소 IAM 권한 준수** | 진단에 필요한 최소 권한(`roles/iam.securityReviewer`, `roles/orgpolicy.policyViewer`, `roles/aiplatform.viewer`)만을 요구하며 불필요한 쓰기 권한을 강제하지 않는다. |
| **NFR-02** | **비대화형 환경 호환성 (CI/CD Ready)** | `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기 없이 안전하게 기본 후보를 채택한다. |
| **NFR-03** | **민감 정보 비식별화 및 보안 규약** | 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며(`sample-ge-project`, `sample-agent-project` 가명 사용), 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다. |
| **NFR-04** | **표준 리소스 라벨링 및 기본 리전 규약** | 에이전트 연동 리소스 생성 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-agent-resolver`, `env=sample`, `created-by=customer-engineer`)을 포함하며, Gemini Enterprise 및 Vertex AI 기본 호출 리전 `global`과 일반 인프라 리전 `asia-northeast3` 표준을 준수한다. |

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 (`FR-*`) | SDD 비기능 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **NFR-02** (비대화형 환경 호환성) | `diagnose.py` |
| **BR-02** (크로스 프로젝트 4대 핵심 정책 정밀 진단) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) | `diagnose.py` |
| **BR-03** (가상 실행 스모크 테스트 지원) | **FR-03** (가상 실행 스모크 테스트 모드) | **NFR-03** (민감 정보 비식별화) | `diagnose.py` |
| **BR-04**, **BR-05** (복구 처방 및 라벨링) | **FR-04** (콘솔 조치 가이드 및 4대 표준 라벨링) | **NFR-04** (표준 리소스 라벨링) | `diagnose.py`, `report.md` |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자 > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 양측 프로젝트와 엔진 ID를 확정한다. |
| **FR-02** | **BR-02** | **핵심 운영 지표 및 설정 상태 정밀 진단** | 양측 프로젝트의 조직 계보, `constraints/iam.allowedPolicyMemberDomains` DRS 정책, GE 서비스 에이전트의 `roles/aiplatform.user` 바인딩, Agent Engine 식별자 규격 및 VPC-SC 경계를 진단하여 `PASS`/`WARN`/`CRITICAL` 등급을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04, BR-05** | **직관적 콘솔 조치 가이드 및 리소스 정리 안내** | 진단 결과 하단에 Google Cloud Console 조치 URL(Bare URL 표준), 크로스 프로젝트 IAM 바인딩/DRS 예외 복구 명령어 및 4대 표준 라벨을 출력한다. |

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 기본 GCP 프로젝트 ID | `-p`/`--project` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `GE_PROJECT_ID` | Gemini Enterprise 웹 앱 프로젝트 ID | `--ge-project` > `-p`/`--project` > `.env` > `PROJECT_ID` |
| `AGENT_PROJECT_ID` | 커스텀 에이전트 호스팅 프로젝트 ID | `--agent-project` > `.env` > 기본값 `sample-agent-project` |
| `LOCATION` | Agent Engine 및 API 리전 | `.env` > `gcloud config` > 기본값 `global` |
| `REASONING_ENGINE_ID` | 대상 Agent Engine 리소스 고유 ID | `--engine-id` > `.env` > 기본값 `8492049182740192841` |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다. 기본 실행 모드 외의 세부 CLI 호출 옵션은 [TDD](TDD.md)를 참고한다.

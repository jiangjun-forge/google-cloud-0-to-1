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

# 시스템 설계서 (SDD): Gemini Enterprise 하이코드 커스텀 에이전트 팩토리 (gemini-enterprise-factory-custom)

본 문서는 `gemini-enterprise-factory-custom`의 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 아키텍처 설계 원리, 보안 경계 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, CLI 옵션 및 구현 명세는 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph L1["Layer 1: User Interaction (Gemini Enterprise app)"]
        User["임직원 / 아키텍트"] -->|"1. GitHub URL 또는 카탈로그 선택"| GEApp["Gemini Enterprise app<br/>웹 포털 (/r/agents)"]
    end

    subgraph L2["Layer 2: Security & IAM Boundary"]
        P4SA["Reasoning Engine P4SA<br/>roles/aiplatform.admin, roles/storage.admin"]
        CustomSA["배포 대행 서비스 계정 (custom-agent-sa)<br/>roles/aiplatform.user, roles/discoveryengine.editor"]
    end

    subgraph L3["Layer 3: Hosting Runtime & Sandbox"]
        GEApp -->|"2. SSE 세션 전달"| Engine["Agent Engine 팩토리 런타임<br/>(ResilientAdkApp / Gemini Flash)"]
        Engine -->|"show_custom_catalog_tool<br/>deploy_enterprise_agent_tool<br/>check_deployment_status_tool"| RE["신규 커스텀 Agent Engine<br/>(Cloud Storage 스테이징 빌드)"]
        P4SA -.->|"하위 런타임 빌드 위임"| RE
        CustomSA -.->|"사내 갤러리 등록 위임"| Engine
    end

    subgraph L4["Layer 4: Target Backend & Data"]
        GCS["Cloud Storage 스테이징 버킷<br/>(.pkl, requirements.txt)"]
        DiscEng["Discovery Engine 사내 갤러리<br/>(/r/agents, adkAgentDefinition)"]
        RE -->|"아티팩트 스테이징"| GCS
        RE -->|"3. adkAgentDefinition 등록"| DiscEng
    end

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#fbbc04,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class User,GEApp portal;
    class P4SA,CustomSA security;
    class Engine,RE runtime;
    class GCS,DiscEng backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Dev as 개발자 / 아키텍트
    participant Portal as Gemini Enterprise (웹 포털)
    participant Engine as Agent Engine (AdkApp 샌드박스)
    participant Tool as deploy_enterprise_agent_tool
    participant Auth as Google ADC (대행 SA 토큰)
    participant GCS as Cloud Storage (스테이징 버킷)
    participant VertexAI as Vertex AI Reasoning Engine API
    participant DiscEng as Discovery Engine REST API

    Dev->>Portal: "https://github.com/... 저장소 에이전트 배포해 줘"
    Portal->>Engine: 세션 쿼리 전달 (Streaming)
    Engine->>Tool: execute(repo_url)

    rect rgb(240, 245, 255)
    note right of Tool: 대행 서비스 계정 인가 및 패키징 단계
    Tool->>Auth: default_credentials.with_scopes()
    Auth-->>Tool: Bearer Access Token 반환
    Tool->>GCS: requirements.txt 및 피클 바이너리 업로드
    GCS-->>Tool: gs://.../agent_engine.pkl 스테이징 완료
    end

    rect rgb(245, 240, 255)
    note right of Tool: 비동기 Agent Engine 호스팅 프로비저닝
    Tool->>VertexAI: POST /reasoningEngines (staging_bucket, package_spec)
    VertexAI-->>Tool: LRO Operation Name 반환 (비동기 빌드)
    loop LRO 폴링
        Tool->>VertexAI: GET /operations/{op_id}
        VertexAI-->>Tool: done: true (Reasoning Engine Resource Name 생성)
    end
    end

    rect rgb(240, 255, 245)
    note right of Tool: Gemini Enterprise app 사내 갤러리 등록
    Tool->>DiscEng: PATCH /assistants/default_assistant/agents/{agent_id}<br/>(adkAgentDefinition, displayName=영문 슬러그)
    DiscEng-->>Tool: 200 OK (state=ENABLED, 갤러리 노출)
    end

    Tool-->>Engine: ToolResult("배포 완료: {agent_id}, 콘솔 명칭 변경 안내")
    Engine-->>Portal: 최종 완료 카드 및 링크 출력
    Portal-->>Dev: "새 에이전트가 사내 갤러리에 등록되었습니다"
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **팩토리 카탈로그 및 GitHub 저장소 직결 배포**: GE App 대화창에서 사내 커스텀 GitHub 저장소 URL(0번) 또는 4대 프리셋(1~4번: 어드민, 노코드 에이전트, 데이터 커넥터, 스킬 팩토리)을 입력하여 개별 에이전트를 독립 프로비저닝한다.
- **Pydantic v2 직렬화 호환성 (`ResilientAdkApp`)**: Google ADK `LlmAgent`가 `cloudpickle` 직렬화 후 역직렬화될 때 `__pydantic_private__` 슬롯이 `None`으로 복원되어 스트리밍 오류가 발생하는 현상을 방지하기 위해 `set_up()`, `streaming_agent_run_with_events()`, `async_stream_query()` 진입 시 슬롯을 자동 초기화한다.
- **단독 배포 장애 격리 및 멱등성**: 각 에이전트는 독립 스펙으로 배포되어 장애 전파를 차단하며, 기등록 에이전트 발견 시 중복 빌드를 중단하거나 `updateMask`로 안전하게 패치한다.

### 2-Tier 인증 분리 및 보안 경계 (2-Tier Auth Split)
- **Tier 1 (사용자 인터페이스 격리)**: 일반 개발자와 아키텍트는 GE App 대화창에서 배포 명령만 전달하며, 프로덕션 스테이징 버킷이나 Discovery Engine 레지스트리에 직접 접근하지 않는다.
- **Tier 2 (전용 서비스 계정 및 P4SA 위임)**: 하위 Agent Engine 빌드는 Reasoning Engine P4SA(`roles/aiplatform.admin`, `roles/storage.admin`)가, 사내 갤러리 등록은 대행 서비스 계정(`custom-agent-sa`, `roles/aiplatform.user`, `roles/discoveryengine.editor`)이 최소 권한으로 분리 수행한다.

### 회복 탄력성 및 가상 실행 설계
- **4계층 캐스케이드 로더 및 2.0초 타임아웃**: 원격 카탈로그 조회 시 2.0초 소켓 타임아웃을 강제하고, 폐쇄망이나 오프라인 장애 시 로컬 `catalog.yaml` 또는 내장 시드로 즉시 폴백한다.
- **결정론적 가상 실행 (`--dry-run`)**: 실제 GCP API 호출이나 로컬 소스 파일 덮어쓰기 없이 `sample-project-id` 가명으로 메모리 상에서 코드와 매니페스트 무결성을 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| NFR ID | 항목 | 기술 규격 및 검증 기준 |
| :--- | :--- | :--- |
| **NFR-01** | 순수 Python 단일 실행 | 외부 쉘 스크립트 없이 `python diagnose.py` 단일 명령으로 에이전트 생성과 진단을 완결한다. |
| **NFR-02** | 표준 소프트웨어 스택 준수 | `google-genai`, `google-adk`, `Agent Engine` 기반의 순수 Python 원클릭 배포 체계를 따른다. |
| **NFR-03** | 결정론적 가상 실행 및 비식별화 | `--dry-run` 모드에서 가명(`sample-project-id`, `sample-ge-app-id`)을 강제하며 실제 사내 식별 정보를 노출하지 않는다. |
| **NFR-04** | 4대 표준 리소스 라벨링 | 생성되는 Agent Engine 런타임, 서비스 계정, 에이전트 매니페스트에 4대 표준 라벨을 필수로 주입한다. |
| **NFR-05** | 단독 배포 장애 격리 및 멱등성 | 개별 에이전트 배포 실패가 타 에이전트에 전파되지 않으며, 기등록 에이전트는 `updateMask` 패치로 멱등성을 유지한다. |
| **NFR-06** | 폐쇄망 소켓 타임아웃 및 폴백 | 원격 조회 시 2.0초 타임아웃을 강제하고 실패 시 로컬 파일 또는 내장 시드로 즉시 폴백한다. |

### 4대 표준 라벨링 및 기본 모델/리전 정책
- **필수 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-custom`, `env=sample`, `created-by=customer-engineer`
- **Gemini 기본 모델 및 호출 리전**: 실행 코드 기본 모델 ID는 `gemini-4-hydrogen`, Gemini API 호출 리전은 `global`, Agent Engine 런타임 배포 리전은 `us-central1`(일반 인프라 리소스는 `asia-northeast3`)을 기본값으로 사용한다.

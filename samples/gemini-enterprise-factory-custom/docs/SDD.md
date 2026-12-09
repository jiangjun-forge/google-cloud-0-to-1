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

본 문서는 `gemini-enterprise-factory-custom`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 2-Tier 보안 경계 및 환경 변수 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 테스트 전략, 테스트 케이스(`FR/NFR -> TC`) 및 세부 CLI 호출 옵션은 [TDD](TDD.md)에서 다룬다.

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

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **순수 Python 단일 실행 및 비대화형 호환** | 외부 쉘 스크립트 없이 `python diagnose.py` 단일 명령으로 동작하며 비대화형 환경에서도 입력 대기 없이 종료한다. |
| **NFR-02** | **표준 소프트웨어 스택 준수** | `google-genai`, `google-adk`, `Agent Engine` 기반의 순수 Python 원클릭 배포 체계를 따른다. |
| **NFR-03** | **결정론적 가상 실행 및 비식별화** | `--dry-run` 모드에서 가명(`sample-project-id`, `sample-ge-app-id`)을 강제하며 실제 사내 식별 정보를 노출하지 않는다. |
| **NFR-04** | **단독 배포 장애 격리 및 멱등성** | 개별 에이전트 배포 실패가 타 에이전트에 전파되지 않으며, 기등록 에이전트는 `updateMask` 패치로 멱등성을 유지한다. |
| **NFR-05** | **폐쇄망 소켓 타임아웃 방어** | 원격 조회 시 2.0초 타임아웃을 강제하고 실패 시 로컬 파일 또는 내장 시드로 즉시 폴백한다. |
| **NFR-06** | **기본 모델 및 리전 규약 준수** | 실행 코드 기본 모델 ID `gemini-4-hydrogen`, Gemini API 호출 리전 `global`, Agent Engine 배포 리전 `us-central1`, 일반 인프라 리전 `asia-northeast3` 표준을 준수한다. |

### 4대 표준 라벨링 및 기본 모델/리전 정책
- **필수 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-custom`, `env=sample`, `created-by=customer-engineer`
- **Gemini 기본 모델 및 호출 리전**: 실행 코드 기본 모델 ID는 `gemini-4-hydrogen`, Gemini API 호출 리전은 `global`, Agent Engine 런타임 배포 리전은 `us-central1`(일반 인프라 리소스는 `asia-northeast3`)을 기본값으로 사용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 (`FR-*`) | SDD 비기능 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (하이코드 에이전트 자동 구축 및 코드 생성) | **FR-01** (에이전트 코어 코드 `agent.py` 생성기) | **NFR-01** (순수 Python 단일 실행) | `diagnose.py` |
| **BR-02** (엔터프라이즈 데이터 및 도구 템플릿) | **FR-02** (BigQuery 및 시스템 도구 `tools.py` 조립) | **NFR-02** (표준 소프트웨어 스택 준수) | `diagnose.py` |
| **BR-03** (Agent Engine 런타임 배포 자동화) | **FR-03** (`deploy.py` 및 의존성 명세 도출) | **NFR-02** (표준 소프트웨어 스택 준수) | `diagnose.py` |
| **BR-04** (GitHub 저장소 직결 무인 배포) | **FR-04** (`--repo` 저장소 검증 및 원클릭 빌드) | **NFR-04** (단독 배포 장애 격리) | `diagnose.py` |
| **BR-05** (Gemini Enterprise app 사내 갤러리 연동) | **FR-05** (`adkAgentDefinition` 바인딩 및 연결 진단) | **NFR-06** (기본 모델 및 리전 규약) | `diagnose.py` |
| **BR-06** (실행 권한 진단 및 환경 분리) | **FR-06** (최소 권한 IAM 진단 및 `report.md` 생성) | **NFR-03** (결정론적 가상 실행 및 비식별화) | `diagnose.py`, `report.md` |
| **BR-07** (표준 리소스 라벨링 적용 의무화) | **FR-07** (에이전트 런타임 및 매니페스트 4대 라벨 주입) | **NFR-06** (기본 모델 및 리전 규약) | `diagnose.py`, `report.md` |
| **BR-08** (2단계 무인 온보딩 및 ChatOps 4대 도구) | **FR-08** (ChatOps 4대 실행 도구 및 추천 질문 칩) | **NFR-01** (순수 Python 단일 실행) | `diagnose.py` |
| **BR-09** (Zero-Catalog 저장소, OpenAPI 직결 합성) | **FR-09** (선언적 레시피 및 케밥 케이스 스캐폴딩) | **NFR-02** (표준 소프트웨어 스택 준수) | `diagnose.py` |
| **BR-10** (배치 식별자 및 `PRIVATE` 초안 격리 배포) | **FR-10** (`batch-id` 라벨 및 `PRIVATE` 초안 격리) | **NFR-04** (단독 배포 장애 격리) | `diagnose.py` |
| **BR-11** (폐쇄망 및 오프라인 회복 탄력성) | **FR-11** (4계층 캐스케이드 로더 및 2.0초 타임아웃 폴백) | **NFR-05** (폐쇄망 소켓 타임아웃 방어) | `diagnose.py` |
| **BR-12** (사전 중복 검증 인터셉터 및 멱등성) | **FR-12** (사전 슬러그 중복 검증 및 `updateMask` 패치) | **NFR-04** (단독 배포 장애 격리 및 멱등성) | `diagnose.py` |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

### FR-01: 하이코드 에이전트 코어 코드(`agent.py`) 생성
- **연관 BR**: `BR-01`
- **구현 상세**: Google ADK 및 `google-genai` SDK 기반으로 다단계 추론과 도구 호출이 내장된 표준 Python `agent.py` 코드를 자동 생성한다.

### FR-02: 엔터프라이즈 데이터 및 도구(`tools.py`) 명세 생성
- **연관 BR**: `BR-02`
- **구현 상세**: BigQuery SQL 질의, 사내 REST API 호출, MCP 도구 연동을 위한 `tools.py` 함수를 ADC 기반 인증 구조로 자동 조립한다.

### FR-03: Agent Engine 런타임 배포 스펙(`deploy.py`) 도출
- **연관 BR**: `BR-03`
- **구현 상세**: Cloud Storage 스테이징 패키징 및 Agent Engine 프로비저닝에 필요한 `deploy.py`와 `requirements.txt`를 도출한다.

### FR-04: GitHub 저장소 URL(`--repo`) 직결 무인 배포
- **연관 BR**: `BR-04`
- **구현 상세**: 개발자가 제공한 GitHub 저장소 URL의 구조를 검증하고 Agent Engine 비동기 LRO 빌드부터 사내 갤러리 등록까지 원클릭으로 완결한다.

### FR-05: Gemini Enterprise app 사내 갤러리(`adkAgentDefinition`) 바인딩 및 진단
- **연관 BR**: `BR-05`
- **구현 상세**: `adkAgentDefinition` JSON 페이로드를 생성하여 `/r/agents` 사내 갤러리에 등록하고 서비스 계정 권한 및 도메인 제한 공유(DRS) 정책 정합성을 사전 검증한다.

### FR-06: 최소 권한 IAM 진단 및 `report.md` 생성
- **연관 BR**: `BR-06`
- **구현 상세**: `roles/aiplatform.user` 및 `roles/discoveryengine.editor` 최소 권한 경계를 점검하고 배포 명세와 진단 결과를 `report.md`로 자동 저장한다.

### FR-07: 에이전트 런타임 및 매니페스트 4대 표준 라벨 주입
- **연관 BR**: `BR-07`
- **구현 상세**: 생성되는 Agent Engine 런타임, 서비스 계정, 매니페스트에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-custom`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입한다.

### FR-08: ChatOps 4대 실행 도구 및 추천 질문 칩 구성
- **연관 BR**: `BR-08`
- **구현 상세**: `show_custom_catalog_tool`, `deploy_enterprise_agent_tool`, `check_deployment_status_tool`, `list_deployed_agents_tool` 4대 도구를 장착하고 `MAX_SUGGESTIONS_COUNT`에 맞춘 핵심 추천 칩 3개를 노출한다.

### FR-09: Zero-Catalog 선언적 레시피 및 소문자 케밥 케이스 스캐폴딩
- **연관 BR**: `BR-09`
- **구현 상세**: 임의의 저장소 URL, OpenAPI 스펙 또는 자연어 요구 사항으로부터 소문자 케밥 케이스 식별자 규격의 하이코드 ADK 에이전트를 즉시 스캐폴딩한다.

### FR-10: 배치 식별자(`batch-id`) 및 `PRIVATE` 초안 격리 등록
- **연관 BR**: `BR-10`
- **구현 상세**: 다중 커스텀 에이전트 배포 시 `PRIVATE` 초안 상태와 고유 `batch-id` 라벨을 부여해 어드민 배치 거버넌스(일괄 승격 및 회수)와 연동한다.

### FR-11: 4계층 캐스케이드 로더 및 2.0초 타임아웃 폴백
- **연관 BR**: `BR-11`
- **구현 상세**: CLI, 환경 변수, 로컬 `catalog.yaml`, 내장 시드 4계층 폴백과 2.0초 소켓 타임아웃을 강제하여 폐쇄망 및 오프라인 장애 시에도 중단 없이 동작한다.

### FR-12: 사전 슬러그 중복 검증 인터셉터 및 멱등성 패치
- **연관 BR**: `BR-12`
- **구현 상세**: 등록 전 사내 포털의 기등록 활성 에이전트를 선조회해 슬러그 충돌 시 중복 빌드를 차단하거나 `updateMask`로 멱등하게 패치한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `REGION` | Agent Engine 배포 리전 | 미지정 시 `us-central1` 적용 |
| `GE_APP_ID` | Gemini Enterprise App 인스턴스 ID | 미지정 시 Discovery Engine 목록 실시간 탐지 |
| `CUSTOM_AGENT_SERVICE_ACCOUNT` | 커스텀 에이전트 배포 대행 서비스 계정 이메일 | 미지정 시 `custom-agent-sa@<PROJECT_ID>.iam.gserviceaccount.com` 자동 조합 |
| `BQ_DATASET_ID` | 하이코드 에이전트가 참조할 기본 BigQuery 데이터셋 ID | 선택적 오버라이드 (미지정 시 대화형 또는 기본 템플릿 사용) |
| `GITHUB_REPO_URL` | 직결 배포 대상 사내 GitHub 저장소 URL | `--repo` 미지정 시 참조 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다. 기본 실행 모드 외의 세부 CLI 호출 옵션은 [TDD](TDD.md)를 참고한다.

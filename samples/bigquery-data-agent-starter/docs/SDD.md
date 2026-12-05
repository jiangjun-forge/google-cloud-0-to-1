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

# 시스템 설계서 (SDD): BigQuery Conversational Analytics Data Agent 45분 완성 스타터 키트

본 문서는 `bigquery-data-agent-starter`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 및 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 테스트 전략, 테스트 케이스(`FR/NFR -> TC`) 및 세부 CLI 호출 옵션은 [TDD](TDD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1 ["Layer 1: User & Interface Layer"]
        User["워크숍 참석자 / 데이터 분석가"]
        CLI["CLI 컨트롤러<br/>(diagnose.py)"]
        BQStudio["BigQuery Studio 대화형 콘솔<br/>(Standalone NL2SQL 질의)"]
        GEPortal["Gemini Enterprise 웹 대화창<br/>(사내 포털 직결 연동)"]
        User --> CLI
        User --> BQStudio
        User --> GEPortal
    end

    subgraph Layer2 ["Layer 2: Security & Governance Boundary"]
        IAMPolicy["IAM 최소 권한 경계<br/>(dataAgentCreator, bigquery.dataEditor)"]
        A2ACard["A2A Agent Card 표준 규격<br/>(a2a_agent_card.json)"]
        CLI --> IAMPolicy
        IAMPolicy --> A2ACard
    end

    subgraph Layer3 ["Layer 3: Hosting Runtime & Managed Fabric"]
        GDATenant["구글 1P 완전 관리형 런타임<br/>(Gemini Data Analytics dataAgents REST API)"]
        DiscEngine["Discovery Engine 사내 갤러리<br/>(assistants/default_assistant/agents)"]
        A2ACard --> GDATenant
        A2ACard -.->|"선택적 직결 바인딩"| DiscEngine
        BQStudio -.-> GDATenant
        GEPortal -.-> DiscEngine
    end

    subgraph Layer4 ["Layer 4: Target Backend & Data Fabric"]
        Dataset["BigQuery 데이터셋<br/>(cymbal_gold)"]
        RawTables["4개 원천 테이블<br/>(pos_transactions_gold, inventory 등)"]
        SemanticView["시맨틱 비즈니스 뷰<br/>(v_cymbal_retail_semantic)"]
        GDATenant --> Dataset
        Dataset --> RawTables
        Dataset --> SemanticView
    end
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor User as 워크숍 참석자 / 아키텍트
    participant CLI as CLI 컨트롤러 (diagnose.py)
    participant BQ as BigQuery REST API (asia-northeast3)
    participant GDA as GDA dataAgents API (global)
    participant DiscEng as Discovery Engine REST API
    participant Chat as BigQuery Studio / GE Web Chat

    rect rgb(240, 245, 255)
    note right of CLI: Step 1: cymbal_gold 데이터 패브릭 구축 (--setup-demo)
    User->>CLI: python diagnose.py --setup-demo
    CLI->>BQ: POST /datasets (cymbal_gold 생성)
    CLI->>BQ: POST /jobs (4개 원천 테이블 DDL/DML 및 실데이터 적재)
    CLI->>BQ: POST /jobs (v_cymbal_retail_semantic 시맨틱 뷰 생성)
    BQ-->>CLI: 200 OK (데이터셋 및 시맨틱 뷰 준비 완료)
    end

    rect rgb(245, 240, 255)
    note right of CLI: Step 2: 1P 관리형 Data Agent 프로비저닝 (--deploy-agent)
    User->>CLI: python diagnose.py --deploy-agent
    CLI->>GDA: POST /projects/.../locations/global/dataAgents (schema, semantic_view)
    GDA-->>CLI: 200 OK (dataAgent Resource Name 생성 완료)
    CLI->>CLI: A2A Agent Card (a2a_agent_card.json) 자동 합성
    end

    rect rgb(240, 255, 245)
    note right of CLI: Step 3: 선택적 사내 갤러리 바인딩 (--register-ge-app)
    opt Gemini Enterprise app 직결 연동 시
        User->>CLI: python diagnose.py --register-ge-app
        CLI->>DiscEng: POST /assistants/default_assistant/agents (a2aAgentDefinition)
        DiscEng-->>CLI: 200 OK (사내 갤러리 등록 완료)
    end
    end

    rect rgb(255, 250, 240)
    note right of Chat: Step 4: 멀티턴 자연어 데이터 질의 (NL2SQL)
    User->>Chat: "지난 분기 카테고리별 순매출과 결품률 분석해 줘"
    Chat->>GDA: Stream Query (Session State)
    GDA->>BQ: 시맨틱 뷰 대상 정밀 SQL 컴파일 및 실행
    BQ-->>GDA: 데이터셋 쿼리 결과 반환
    GDA-->>Chat: 자연어 답변, 수치 요약 테이블, 추천 후속 질의 칩 출력
    Chat-->>User: 결과 브리핑 및 시각화 완료
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **구글 1P 완전 관리형 런타임 표준**: 커스텀 컨테이너 빌드나 유휴 VM 호스팅 없이 GDA(`geminidataanalytics.googleapis.com`) `dataAgents` REST API를 호출하여 데이터 에이전트를 즉시 프로비저닝한다.
- **이원화 배포 경로 통합**: BigQuery Studio 콘솔 단독(Standalone) 활용과 A2A Agent Card(`a2a_agent_card.json`) 기반 Gemini Enterprise app 사내 갤러리 직결 등록을 단일 CLI로 지원한다.
- **시맨틱 뷰 및 골든 프롬프트 기반 검증**: 4개 원천 테이블 위에 `v_cymbal_retail_semantic` 뷰를 구축하고 순매출 비교, 결품 예상 커버 시간(6시간 이하) 탐지, 캐셔 프로모션 남용 이상 거래 진단의 3대 골든 프롬프트로 NL2SQL 정확도를 검증한다.

### 보안 경계 및 복원력 설계
- **단계별 최소 권한 분리**: 스몰셋 구축(`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`), GDA 에이전트 생성(`roles/geminidataanalytics.dataAgentCreator`), 선택적 사내 갤러리 등록(`roles/discoveryengine.admin`) 권한을 단계별로 분리한다.
- **실패 복원력 및 비용 누수 차단**: Discovery Engine API 등록이 불가한 환경에서는 콘솔 UI 수동 등록용 `System Instructions`와 `Verified Queries` 출력 경로(`--agent-config`)로 폴백한다. `--dry-run` 가상 실행과 원클릭 정리(`--teardown`)로 실습 전후 비용 리스크를 통제한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 구분 | 상세 기준 |
| :---: | :--- | :--- |
| **NFR-01** | 모의 실행 (`--dry-run`) | 외부 네트워크나 GCP 권한 없이 `python diagnose.py --dry-run` 명령만으로 45분 타임라인, SQL DDL/DML, GDA 페이로드, A2A 카드를 1초 내에 출력한다. |
| **NFR-02** | 보안 및 PII 배제 | 모든 소스 코드, DDL, 샘플 데이터에 기업 고유 명칭이나 개인 식별 정보(PII)를 포함하지 않으며 표준 가명(`sample-project-id`, `cymbal_gold`)만 사용한다. |
| **NFR-03** | 코드 독립성 | 타 샘플이나 외부 모듈을 참조하지 않고 단일 폴더 단독으로 자체 완결 실행된다. |
| **NFR-04** | FinOps 자원 추적성 | 워크숍 실습 인프라가 사내 거버넌스 및 FinOps 시스템에서 자동 식별되도록 4대 표준 라벨 태깅을 강제한다. |

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: BigQuery 데이터셋, 테이블, 뷰 및 GDA 리소스 생성 시 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=bigquery-data-agent-starter,env=sample,created-by=customer-engineer`).
- **기본 리전 정책**: BigQuery 데이터셋 및 스몰셋 인프라는 서울 리전(`asia-northeast3`)을 기본값으로 적용하고, GDA `dataAgents` 런타임 호출 리전은 `global`을 기본값으로 고정한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 (`FR-*`) | SDD 비기능 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (스몰셋 데이터셋 자동 구성) | **FR-01**, **FR-02** (설정 탐색 및 BigQuery DDL/DML 구축) | **NFR-01**, **NFR-03** | `diagnose.py` (`resolve_config`, `setup_smallset_demo`) |
| **BR-02** (시맨틱 골드 뷰 생성) | **FR-02** (표준 비즈니스 수식 내장 뷰 생성) | **NFR-02** (PII 배제 가명) | `diagnose.py` (`setup_smallset_demo`) |
| **BR-03** (GDA dataAgents 자동 프로비저닝) | **FR-03** (GDA dataAgents REST API 호출) | **NFR-03** (코드 독립성) | `diagnose.py` (`create_gda_data_agent`, `--deploy-agent`) |
| **BR-04** (A2A Agent Card 표준 규격 도출) | **FR-04** (A2A 표준 메타데이터 매니페스트 합성) | **NFR-03** (코드 독립성) | `diagnose.py` (`build_a2a_agent_card`) |
| **BR-05** (Gemini Enterprise app 직결 연동) | **FR-05** (Discovery Engine 사내 갤러리 등록) | **NFR-03** (코드 독립성) | `diagnose.py` (`register_agent_to_ge_app_api`, `--register-ge-app`) |
| **BR-06** (콘솔 UI 수동 등록 보조 가이드) | **FR-06** (System Instructions 가이드 출력) | **NFR-01** (모의 실행 지원) | `diagnose.py` (`export_data_agent_config`) |
| **BR-07**, **BR-08** (올인원 배포 및 골든 프롬프트) | **FR-07** (워크숍 타임라인 및 골든 프롬프트 3선 출력) | **NFR-01**, **NFR-02** | `diagnose.py` (`print_workshop_guide_and_prompts`, `--all`) |
| **BR-09** (원클릭 리소스 정리) | **FR-08** (실습 자원 일괄 삭제) | **NFR-04** (FinOps 추적성) | `diagnose.py` (`teardown_demo_environment`, `--teardown`) |
| **BR-10** (자원 거버넌스 라벨링) | **FR-09** (사내 4대 필수 라벨링 주입) | **NFR-04** (FinOps 추적성) | `diagnose.py` (`inject_mandatory_labels`), `README.md` |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

### FR-01: 계층형 환경 설정 탐색 및 확정
- **구현 모듈**: `resolve_config`
- **구현 상세**: CLI 인자, `.env`, `gcloud config get-value project`, `gcloud projects describe`를 순차 탐색하고 프로젝트 및 워크숍 실행 설정을 확정한다.

### FR-02: BigQuery 스몰셋 데모 데이터셋 자동 구축
- **구현 모듈**: `setup_smallset_demo`
- **구현 상세**: `cymbal_gold` 데이터셋 내에 4개 테이블 DDL, 샘플 데이터 `INSERT INTO`, `v_cymbal_retail_semantic` 뷰 SQL을 BigQuery API로 실행한다.

### FR-03: GDA Data Agent 원클릭 프로비저닝
- **구현 모듈**: `create_gda_data_agent`
- **구현 상세**: GDA REST API(`geminidataanalytics.googleapis.com/v1beta`)를 호출하여 `stagingContext` 및 `publishedContext`에 시스템 지침, 테이블 참조, 검증된 쿼리 3쌍을 주입하고 LRO를 대기한다.

### FR-04: A2A Agent Card 표준 규격 빌드
- **구현 모듈**: `build_a2a_agent_card`
- **구현 상세**: A2UI, `starter_prompts`, `full_history_when_stateless` 확장을 포함하는 A2A Agent Card 표준 규격을 빌드하고 `a2a_agent_card.json`으로 저장한다.

### FR-05: Gemini Enterprise app 직결 등록
- **구현 모듈**: `register_agent_to_ge_app_api`
- **구현 상세**: Discovery Engine REST API(`discoveryengine.googleapis.com/v1alpha`)를 호출하여 GE App 엔진에 A2A 에이전트를 직결 등록하고, 실패 시 콘솔 UI 수동 등록 가이드를 제공한다.

### FR-06: 콘솔 수동 생성용 지침 및 검증 쿼리 출력
- **구현 모듈**: `export_data_agent_config`
- **구현 상세**: 콘솔 UI 수동 생성을 위한 System Instructions와 Verified Queries를 출력한다.

### FR-07: 45분 핸즈온 워크숍 가이드 및 골든 프롬프트 3선 제공
- **구현 모듈**: `print_workshop_guide_and_prompts`
- **구현 상세**: 45분 워크숍 타임라인과 골든 프롬프트 3선의 자연어 질문, 기대 SQL, 샘플 응답 행을 출력한다.

### FR-08: 실습 리소스 안전 정리 (Teardown)
- **구현 모듈**: `teardown_demo_environment`
- **구현 상세**: `--teardown` 실행 시 BigQuery 데이터셋과 GDA Data Agent 리소스를 안전하게 삭제한다.

### FR-09: 4대 표준 리소스 라벨링 주입
- **구현 모듈**: `inject_mandatory_labels`
- **구현 상세**: 데이터셋, 테이블, 뷰, GDA 리소스 생성 시 4대 표준 라벨을 누락 없이 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `PROJECT_NUMBER` | Google Cloud 프로젝트 번호 | `gcloud projects describe` 자동 조회 (가상 실행 시 `123456789012`) |
| `BQ_DATASET_ID` | 스몰셋 BigQuery 데이터셋 ID | 기본값 `cymbal_gold` 적용 |
| `LOCATION` | BigQuery 데이터셋 배포 리전 | 기본값 `asia-northeast3` 적용 |
| `GDA_LOCATION` | GDA `dataAgents` API 호출 리전 | 기본값 `global` 적용 |
| `DATA_AGENT_NAME` | 생성할 BigQuery Data Agent 이름 | 기본값 `cymbal-retail-data-agent` 적용 |
| `GE_APP_ID` | 직결 연동할 Gemini Enterprise app ID | 미지정 시 Standalone(BigQuery Studio) 전용 모드로 동작 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다. 기본 실행 모드 외의 세부 CLI 호출 옵션은 [TDD](TDD.md)를 참고한다.

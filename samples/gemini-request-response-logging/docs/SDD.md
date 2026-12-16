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

# 시스템 설계서 (SDD): Gemini API 요청 및 응답 BigQuery 자동 로깅 (`gemini-request-response-logging`)

본 문서는 `gemini-request-response-logging`의 4계층 시스템 런타임 토폴로지, 종단간 제어 시퀀스, 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

별도 리버스 프록시 없이 Vertex AI 파운데이션 모델 자체 설정(`request_response_logging_config`)으로 BigQuery에 요청 및 응답 페이로드를 비동기 스트리밍 적재하는 4계층 토폴로지다.

```mermaid
flowchart TB
    subgraph Layer1["1. 트래픽 및 클라이언트 계층 (Traffic & Client Layer)"]
        ClientApp["사내 애플리케이션 / 챗봇 클라이언트"] -->|"1. Gemini API 추론 호출"| ModelEndpoint["Vertex AI 모델 엔드포인트"]
        Auditor["데이터 보안팀 / 감사관"] -->|"진단 및 토큰 분석 실행"| CLI["진단 컨트롤러<br/>(diagnose.py)"]
    end

    subgraph Layer2["2. 로깅 구성 및 IAM 권한 경계 (Logging & IAM Boundary)"]
        LogConfig{"파운데이션 모델 로깅 설정<br/>(request_response_logging_config)"}
        ServiceAgent["Vertex AI 서비스 에이전트<br/>- roles/bigquery.dataEditor"]
    end

    subgraph Layer3["3. 분석 및 모니터링 런타임 (Analysis Runtime)"]
        Engine["토큰 및 호출 분석 엔진<br/>(사용자별/서비스 계정별 토큰 소모량 집계)"]
    end

    subgraph Layer4["4. 대상 백엔드 서비스 계층 (Target Backend Services)"]
        Model["Vertex AI 파운데이션 모델<br/>(Gemini Flash)"]
        BQTable[("BigQuery 파티션 로그 테이블<br/>(gcp_logs.model_request_response_logs)")]
    end

    ModelEndpoint --> LogConfig
    LogConfig --> Model
    Model -->|"사용자 즉각 응답"| ClientApp
    Model -->|"2. 완전 관리형 백엔드 스트리밍"| ServiceAgent
    ServiceAgent -->|"3. 비동기 로그 적재"| BQTable

    CLI -->|"4. 표준 분석 SQL 실행"| BQTable
    BQTable -->|"로그 데이터 반환"| Engine
    Engine -->|"5. 부서별 토큰 정산 리포트 출력"| Auditor

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class ClientApp,Auditor,CLI,ModelEndpoint portal;
    class LogConfig,ServiceAgent security;
    class Engine runtime;
    class Model,BQTable backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

사전 환경 점검 후 Vertex AI 내장 자동 로깅을 활성화하여 프롬프트와 응답을 BigQuery에 실시간 스트리밍 적재하고, 표준 SQL로 사용자 및 서비스 계정별 토큰 소비량을 집계한다.

```mermaid
sequenceDiagram
    actor Engineer as 인프라 / FinOps 엔지니어
    participant CLI as 진단 CLI (diagnose.py)
    participant VertexAI as Vertex AI (Gemini Foundation Model)
    participant BQ as BigQuery (요청 및 응답 로깅 데이터셋)
    participant Audit as 감사 및 리포트 엔진

    Engineer->>CLI: python diagnose.py --dry-run

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 사전 환경 진단 및 대상 데이터셋 검증
    CLI->>CLI: gcloud 설정 및 환경 변수 자동 탐색 (Cascade Fallback)
    CLI->>BQ: datasets.get(datasetId="gcp_logs")
    BQ-->>CLI: 200 OK (데이터셋 존재 및 4대 필수 라벨 검증)
    end

    rect rgb(245, 240, 255)
    note right of VertexAI: 2단계: Gemini API 호출 및 내장 자동 스트리밍 적재
    CLI->>VertexAI: generate_content(model="gemini-4-hydrogen", prompt="...")
    VertexAI->>VertexAI: 프롬프트 추론 및 토큰 메타데이터 산출
    VertexAI-->>CLI: GenerationResponse(응답 텍스트 반환)
    VertexAI->>BQ: streaming_insert(prompt, response, user_identity, token_counts)
    BQ-->>VertexAI: 200 OK (파이프라인 비동기 적재 완료)
    end

    rect rgb(255, 245, 240)
    note right of Audit: 3단계: 사용자별 토큰 소비량 집계 및 진단 리포트 생성
    CLI->>BQ: jobs.query("SELECT user_id, SUM(total_tokens) ... GROUP BY user_id")
    BQ-->>CLI: QueryResults(사용자별/서비스 계정별 토큰 사용량)
    CLI->>Audit: 진단 결과 평가 및 report.md 자동 생성/갱신
    Audit-->>Engineer: 종합 진단 결과 및 콘솔 URL 출력
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- 자체 구축 리버스 프록시는 단일 장애점(SPOF) 위험과 추가 네트워크 지연, ETL 유지 보수 공수를 유발한다. Vertex AI 네이티브 요청 및 응답 로깅을 사용하면 애플리케이션 응답 경로와 분리된 비동기 파이프라인으로 BigQuery 파티션 테이블에 원문과 `usageMetadata`를 적재한다.
- 적재된 JSON 컬럼(`full_request`, `full_response`)에서 `JSON_VALUE` 및 `SAFE_CAST` 표준 SQL로 `promptTokenCount`, `candidatesTokenCount`, `totalTokenCount`를 집계해 부서 및 계정별 정산 데이터를 확보한다.

### 보안 경계 및 복원력 설계
- **IAM 권한 경계**: 실행 계정은 `roles/aiplatform.user`와 `roles/bigquery.dataEditor`만 보유하며, 백엔드 스트리밍 적재는 Vertex AI 서비스 에이전트가 대행한다.
- **무중단 및 가상 검증**: `--skip-inference` 플래그로 추론 과금 없이 BigQuery 로깅 구성만 점검할 수 있으며, `--dry-run` 모드에서 외부 API 호출 없이 전체 집계 표와 표준 SQL을 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 권한(`roles/aiplatform.user`, `roles/bigquery.dataEditor`)만을 요구하며, 불필요한 쓰기 권한을 강제하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: `report.md` 저장 시 스크립트 실행 작업 디렉터리(`cwd`)와 무관하게 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 파일 유실을 방지한다.

### 거버넌스 및 모델 리전 정책
- **4대 필수 표준 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-request-response-logging`, `env=sample`, `created-by=customer-engineer`
- **기본 모델 및 리전**: 실행 코드 기본 모델은 `gemini-4-hydrogen`, Vertex AI 호출 리전은 `global`, BigQuery 데이터셋 등 일반 인프라 리전은 `asia-northeast3`을 적용한다.
- **비식별화 기준**: 모의 집계 출력은 `sample-project-id` 및 `example.com` 표준 가명 계정만 사용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 대상 리소스 자동 탐지) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (BigQuery 데이터셋 및 Vertex AI 로깅 정밀 진단) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`check_bigquery_dataset`, `check_api_enabled`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`print_mock_results`, `--dry-run`) |
| **BR-04** (표준 분석 SQL, 조치 가이드 및 리포트 생성) | **FR-04** (직관적 콘솔 조치 가이드 및 리포트 자동 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `diagnose.py` (`ensure_dataset_exists`), `README.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 대상 리소스 자동 탐지) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (BigQuery 데이터셋 및 Vertex AI 로깅 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |
| **BR-04** (표준 분석 SQL, 조치 가이드 및 리포트 생성) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--config`, `--dataset`, `--dry-run`, `--location`, `--model`, `--project`, `--skip-inference`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트 및 대상 리소스를 자동 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: 대상 BigQuery 데이터셋 상태, Vertex AI API 활성화 여부 및 요청 및 응답 로깅 설정을 수집하여 정상(`PASS`), 주의(`WARN`), 위험(`FAIL`) 등급을 산출한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 사용자별 토큰 집계 표와 SQL을 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리포트 자동 생성
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 결과 하단에 Google Cloud 콘솔 조치 URL(Bare URL 표준)과 BigQuery 표준 분석 SQL을 출력하고 복습용 리포트(`report.md`)를 자동 생성 및 갱신한다.

### FR-05: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-05`
- **구현 상세**: BigQuery 데이터셋 생성 시 `managed-by=google-cloud-0-to-1`, `scenario=gemini-request-response-logging`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 GCP 프로젝트 ID | 미지정 시 `gcloud config get-value project` 자동 감지 |
| `LOCATION` | Vertex AI API 호출 리전 | `global` |
| `BQ_DATASET_ID` | 요청 및 응답 로그 저장 BigQuery 데이터셋 ID | `gcp_logs` |
| `MODEL_ID` | 테스트 추론 및 로깅 대상 모델 ID | `gemini-4-hydrogen` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

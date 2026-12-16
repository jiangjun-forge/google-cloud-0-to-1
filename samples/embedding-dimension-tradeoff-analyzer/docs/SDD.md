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

# 시스템 설계서 (SDD): 임베딩 벡터 차원 축소에 따른 용량 절감 및 검색 정확도 비교 분석기

본 문서는 `embedding-dimension-tradeoff-analyzer`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 및 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Query Ingress (질의 및 데이터 인그레스)"]
        UserQuery["검색 사용자 질의 (RAG 프런트엔드)"]
        DataScientist["데이터 과학자 / 검색 엔지니어"]
        SampleCorpus["사내 실데이터 (CSV/JSONL/TXT 표본)"]
    end

    subgraph Layer2["Layer 2: MRL & Vector Policy Boundary (임베딩 정책 경계)"]
        MRLPolicy["Matryoshka Representation Learning (MRL)"]
        DimConfig["차원 축소 정책 (3072d -> 1536d -> 768d -> 512d -> 256d -> 128d)"]
        SafetyCap["1,000건 안전 표본 제한 (API 비용 누수 차단)"]
    end

    subgraph Layer3["Layer 3: Serving & Diagnostic Runtime (런타임 분석 엔진)"]
        EmbeddingModel["Vertex AI gemini-embedding-001 (통합 다국어 MRL)"]
        AnalyzerCLI["diagnose.py 정확도(Recall/MRR) 및 용량 트레이드오프 분석기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & Vector Storage (벡터 저장소)"]
        BigQueryVector["BigQuery Vector Search (테이블 스토리지)"]
        VectorSearchIndex["Vertex AI Vector Search (메모리 인덱스 노드)"]
    end

    UserQuery --> MRLPolicy
    SampleCorpus --> SafetyCap
    SafetyCap --> MRLPolicy
    MRLPolicy --> DimConfig
    DimConfig --> EmbeddingModel
    EmbeddingModel --> BigQueryVector
    EmbeddingModel --> VectorSearchIndex
    DataScientist --> AnalyzerCLI
    AnalyzerCLI --> EmbeddingModel
    AnalyzerCLI --> ReportOutput
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor DS as 데이터 과학자 / AI 엔지니어
    participant CLI as 진단 CLI (diagnose.py)
    participant Model as Vertex AI (gemini-embedding-001)
    participant Evaluator as 유사도 및 품질 평가 엔진
    participant Report as 진단 리포트 생성기 (report.md)

    DS->>CLI: python diagnose.py --dry-run

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 사내 표본 데이터 로드 및 기준점 벡터 생성
    CLI->>CLI: 표본 코퍼스(1,000건) 로드 및 차원 목록 정렬 (3072d -> 128d)
    CLI->>Model: get_embeddings(texts, output_dimensionality=3072)
    Model-->>CLI: BaselineEmbeddings (3072차원 기준점 벡터)
    end

    rect rgb(245, 240, 255)
    note right of Evaluator: 2단계: 축소 차원 MRL 추출 및 정확도/용량 평가
    loop 축소 차원별 (1536d, 768d, 512d, 256d, 128d)
        CLI->>Model: get_embeddings(texts, output_dimensionality=dim)
        Model-->>CLI: ReducedEmbeddings
        CLI->>Evaluator: 코사인 유사도 랭킹 산출 (Top-1 / Top-3 Recall, MRR)
        Evaluator-->>CLI: QualityMetrics (정확도 손실률, 레이턴시, 인덱스 RAM 절감량)
    end
    end

    rect rgb(255, 245, 240)
    note right of Report: 3단계: 트레이드오프 분석 및 최적 티어 처방
    CLI->>Report: generate_markdown_report(QualityMetrics)
    Report->>Report: Tier 1(초절감: 128d/256d), Tier 2(균형: 512d/768d), Tier 3(고정밀: 3072d) 처방
    Report-->>DS: 종합 비교표 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **MRL 기반 통합 다국어 차원 축소 평가**: 한국어, 영어 및 코드 통합 MRL 모델(`gemini-embedding-001`, 최대 `3072d`)과 영어/코드 경량 모델(`text-embedding-005`, 최대 `768d`)의 `output_dimensionality` 기능을 활용해 큰 차원부터 작은 차원까지 일괄 벤치마크한다 (`text-multilingual-embedding-002`는 고정 768차원으로 MRL 미지원).
- **3대 최적 티어링(Tiering) 권고**: 100만 벡터 기준 Float32 인덱스 RAM 절감률과 Top-1/Top-3 Recall, MRR, 레이턴시 단축 배수를 종합해 Tier 1(초절감 `128d`/`256d`), Tier 2(균형 `512d`/`768d`), Tier 3(고정밀 `3072d`)를 정량 권고한다.
- **공식 참조 문서**:
  - Vertex AI 텍스트 임베딩 생성 ( https://cloud.google.com/vertex-ai/generative-ai/docs/embeddings/get-text-embeddings )
  - Vertex AI Vector Search 개요 ( https://cloud.google.com/vertex-ai/docs/vector-search/overview )

### 보안 경계 및 복원력 설계
- **비용 상한 표본 제한 및 읽기 전용 경계**: 기본 평가 표본을 1,000건으로 제한하여 임베딩 API 비용 누수를 차단하며, `roles/aiplatform.user` 및 `roles/bigquery.jobUser` 최소 권한으로 임베딩 계산만 수행하고 인프라를 자동 생성하지 않는다.
- **가상 실행 및 비대화형 복원력**: `--dry-run` 모드에서 외부 API 호출 없이 내장 벤치마크 시뮬레이션으로 1초 내 트레이드오프 비교표를 검증하며, 비대화형 환경(`not sys.stdin.isatty()`)에서도 안전하게 동작한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance: 1 NFR = 1 Atomic Concern)

- **NFR-01 (최소 IAM 권한 및 비용 상한 표본 제한)**: `roles/aiplatform.user`, `roles/bigquery.jobUser` 최소 권한만 요구하며 기본 평가 표본을 1,000건으로 제한해 임베딩 API 비용 누수와 인프라 변경을 차단한다.
- **NFR-02 (비대화형 환경 무정지 호환성)**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 및 실환경 프로젝트 비식별화)**: 소스 코드 및 출력 리포트에 실제 프로젝트 ID나 개인 식별 정보(PII)를 노출하지 않고 `sample-project-id` 가명을 적용한다.
- **NFR-04 (서울 리전 및 통합 MRL 모델 기본값 준수)**: 임베딩 기본 모델은 `gemini-embedding-001`, 기본 인프라 리전은 서울 리전(`asia-northeast3`)을 적용한다.

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: Vector Search 인덱스 및 BigQuery 데이터셋 생성 시 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=embedding-dimension-tradeoff-analyzer,env=sample,created-by=customer-engineer`).

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 파라미터 확정) | **FR-01** (계층형 환경 설정 탐색 및 모델/차원/표본 확정) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (MRL 다차원 검색 정확도 비교 평가) | **FR-02** (기준 차원 대비 Top-1/Top-3 Recall 및 MRR 평가) | `diagnose.py` (`evaluate_dimension_quality`) |
| **BR-03** (전사 벡터 규모 기반 RAM 절감 추산) | **FR-03** (Float32 기준 인덱스 RAM 절감량 및 절감률 산출) | `diagnose.py` (`calculate_memory_savings`) |
| **BR-04** (가상 실행 기반 무중단 사전 검증) | **FR-04** (`--dry-run` 외부 무호출 스모크 테스트 모드) | `diagnose.py` (`get_mock_eval_results`) |
| **BR-05** (3대 최적 티어링 및 SDK 코드 제시) | **FR-05** (Tier 1/2/3 권고 및 `output_dimensionality` SDK 처방) | `diagnose.py` (`build_tier_recommendations`) |
| **BR-06** (마크다운 리포트 및 콘솔 경로 생성) | **FR-06** (`report.md` 자동 덮어쓰기 및 콘솔 Bare URL 출력) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-07** (4대 표준 리소스 라벨링 준수) | **FR-07** (Vector Search 및 BigQuery 가이드 내 4대 표준 라벨 주입) | `diagnose.py`, `README.md`, `report.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 파라미터 확정) | **NFR-02**, **NFR-04** |
| **BR-02** (MRL 다차원 검색 정확도 비교 평가) | **NFR-01**, **NFR-04** |
| **BR-03** (전사 벡터 규모 기반 RAM 절감 추산) | **NFR-01** |
| **BR-04** (가상 실행 기반 무중단 사전 검증) | **NFR-03** |
| **BR-05** (3대 최적 티어링 및 SDK 코드 제시) | **NFR-04** |
| **BR-06** (마크다운 리포트 및 콘솔 경로 생성) | **NFR-03** |
| **BR-07** (4대 표준 리소스 라벨링 준수) | **NFR-03** |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~, 1 FR = 1 Atomic Concern)

### FR-01: 계층형 환경 설정 탐색 및 모델/차원/표본 확정
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자 > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트, 리전, 임베딩 모델(`gemini-embedding-001` 기본), 차원 목록, 표본 상한(`--sample-count`) 및 기준 벡터 수(`--projected-vectors`)를 확정한다.

### FR-02: 기준 차원 대비 Top-1/Top-3 Recall 및 MRR 평가
- **연관 BR**: `BR-02`
- **구현 상세**: 기준 최대 차원(`3072d`) 대비 각 축소 차원의 코사인 유사도 랭킹 기반 Top-1/Top-3 Recall, MRR 및 검색 레이턴시 변화를 정량 평가한다.

### FR-03: Float32 기준 인덱스 RAM 절감량 및 절감률 산출
- **연관 BR**: `BR-03`
- **구현 상세**: 전사 기준 벡터 수(`--projected-vectors`, 기본 100만 건)를 바탕으로 각 축소 차원별 Float32 인덱스 RAM 소요량과 기준 차원 대비 절감률을 계산한다.

### FR-04: `--dry-run` 외부 무호출 스모크 테스트 모드
- **연관 BR**: `BR-04`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 Vertex AI API 호출을 우회하고 내장 시뮬레이션 표본 데이터로 1초 이내에 전체 벤치마크를 완주한다.

### FR-05: Tier 1/2/3 권고 및 `output_dimensionality` SDK 처방
- **연관 BR**: `BR-05`
- **구현 상세**: 정확도 손실률과 용량 절감률 기준으로 Tier 1(초절감), Tier 2(균형), Tier 3(고정밀) 권장 차원과 `google-genai` SDK `output_dimensionality` 적용 코드를 출력한다.

### FR-06: `report.md` 자동 덮어쓰기 및 콘솔 Bare URL 출력
- **연관 BR**: `BR-06`
- **구현 상세**: 차원별 트레이드오프 비교표, 티어링 권고, SDK 코드 및 Vertex AI Vector Search 콘솔 Bare URL을 담은 `report.md`를 스크립트 디렉터리 절대 경로에 자동 생성 및 덮어쓴다.

### FR-07: Vector Search 및 BigQuery 가이드 내 4대 표준 라벨 주입
- **연관 BR**: `BR-07`
- **구현 상세**: Vector Search 인덱스 및 BigQuery 데이터셋 생성 가이드에 `managed-by=google-cloud-0-to-1`, `scenario=embedding-dimension-tradeoff-analyzer`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨을 누락 없이 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `LOCATION` | Vertex AI 임베딩 호출 리전 | 기본값 `asia-northeast3` 적용 |
| `MODEL_NAME` | 임베딩 파운데이션 모델 ID | 기본값 `gemini-embedding-001` 적용 |
| `DIMENSIONS` | 비교 대상 차원 목록(콤마 구분) | 기본값 `3072,1536,768,512,256,128` 적용 |
| `SAMPLE_COUNT` | 평가 표본 건수 제한 | 기본값 `1000` 적용 |
| `PROJECTED_VECTOR_COUNT` | 인덱스 RAM 추산 기준 벡터 수 | 기본값 `1000000` 적용 |
| `DATA_PATH` | 사내 실데이터 파일 경로 | 미지정 시 내장 벤치마크 코퍼스 사용 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

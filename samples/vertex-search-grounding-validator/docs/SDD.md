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

# 시스템 설계서 (SDD): Vertex AI Search 데이터 저장소 색인 및 그라운딩 정합성 진단기 (vertex-search-grounding-validator)

본 문서는 `vertex-search-grounding-validator` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, RAG 그라운딩 정합성 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~`FR-06`) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Query Ingress (사용자 대화 및 그라운딩 질의)"]
        direction TB
        EndUser["사내 임직원 / AI 애플리케이션"]
        UserQuery["자연어 질문 / 프로브 질의<br/>(예: '2026 클라우드 보안 정책 가이드라인')"]
        EndUser --> UserQuery
    end

    subgraph Layer2["Layer 2: Identity & Access Boundary (서비스 에이전트 권한 경계)"]
        direction TB
        ServiceAgent["Discovery Engine 서비스 에이전트<br/>(service-PROJECT_NUMBER@gcp-sa-discoveryengine.iam.gserviceaccount.com)"]
        StorageViewerRole["스토리지 객체 뷰어 권한<br/>(roles/storage.objectViewer)"]
        ServiceAgent --- StorageViewerRole
    end

    subgraph Layer3["Layer 3: Serving & Diagnostic Runtime (검색 엔진 및 진단 런타임)"]
        direction TB
        SearchValidator["vertex-search-grounding-validator<br/>(diagnose.py)"]
        DataStoreEngine["Vertex AI Search (Discovery Engine)<br/>(Data Store: customer-faq-ds, Layout Parser)"]
        GroundingProbe["그라운딩 검색 품질 & 신뢰도 평가기"]
        SearchValidator --> GroundingProbe
        DataStoreEngine --> GroundingProbe
    end

    subgraph Layer4["Layer 4: Target Backend & Storage (원본 스토리지 및 Gemini 추론)"]
        direction TB
        SourceBucket["Cloud Storage 원본 문서 버킷<br/>(gs://demo-customer-faqs / PDF, HTML)"]
        GeminiModel["Gemini Flash 모델<br/>(Search Grounding 연동 추론)"]
    end

    UserQuery ==>|"그라운딩 검색 요청"| DataStoreEngine
    ServiceAgent ==>|"문서 동기화 & 청킹"| SourceBucket
    SourceBucket -.->|"색인 누락률 / 파서 검증"| SearchValidator
    DataStoreEngine ==>|"관련 청크 인출 (Top-k)"| GeminiModel
    GeminiModel --> EndUser
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Engineer as AI / RAG 엔지니어
    participant CLI as CLI 컨트롤러 (diagnose.py)
    participant StorageAPI as Cloud Storage API (원본 문서)
    participant EngineAPI as Discovery Engine API (데이터 저장소)
    participant IAMAPI as Cloud Resource Manager API (SA 권한)
    participant GeminiAPI as Vertex AI Search API (프로브 질의)
    participant FileSys as 로컬 파일 시스템 (report.md)

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 원본 스토리지 대비 데이터 저장소 색인 상태 실사
    Engineer->>CLI: python diagnose.py -p $PROJECT_ID -d $DATASTORE_ID -b $BUCKET
    CLI->>StorageAPI: gcloud storage objects list gs://$BUCKET
    StorageAPI-->>CLI: 원본 객체 수 및 파일 포맷(PDF, HTML) 반환
    CLI->>EngineAPI: discoveryengine dataStores get / documents list
    EngineAPI-->>CLI: 색인 완료 문서 수, 적용 파서, 청킹 단위 반환
    CLI->>IAMAPI: gcloud projects get-iam-policy $PROJECT_ID
    IAMAPI-->>CLI: Discovery Engine SA의 roles/storage.objectViewer 보유 여부 반환
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 그라운딩 검색 품질 측정 및 처방 리포트 생성
    CLI->>GeminiAPI: search probe query ("2026 클라우드 보안 정책 가이드라인")
    GeminiAPI-->>CLI: 검색 청크 목록 및 그라운딩 신뢰도 점수 반환
    CLI->>CLI: 색인 누락율, 파서 적합성, 그라운딩 품질 종합 판정 (PASS/WARN/FAIL)
    CLI->>FileSys: save_markdown_report(report.md)
    FileSys-->>CLI: 덮어쓰기 완료
    CLI-->>Engineer: 터미널 종합 리포트 및 Layout Parser 전환/재색인 명령어 브리핑
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- **원본 대 색인 4축 정합성 검증**: Cloud Storage 원본 문서와 Vertex AI Search(Discovery Engine) 데이터 저장소 간의 (1) 색인 누락률, (2) 복합 PDF 표 및 다단 레이아웃 대응용 Layout Parser 및 청킹(200~500 토큰) 설정, (3) `gcp-sa-discoveryengine` 서비스 에이전트의 `roles/storage.objectViewer` 권한, (4) 프로브 질의 기반 그라운딩 신뢰도 점수(Grounding Score)를 통합 진단한다.
- **최소 읽기 권한 경계**: 진단 스크립트는 `roles/discoveryengine.viewer`와 `roles/storage.objectViewer` 최소 조회 권한만 요구하며, 델타 재색인 트리거 및 서비스 에이전트 IAM 부여는 운영자가 생성된 명령어를 검토 후 실행한다.
- **가상 실행 및 비대화형 복원력**: `--dry-run` 모드에서 모의 데이터 저장소 2개(`enterprise-knowledge-ds`, `customer-faq-ds`)의 색인율과 그라운딩 점수를 즉시 시뮬레이션하며, `sys.stdin.isatty()` 분기로 비대화형 환경에서 안전하게 동작한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

### 비기능적 기술 요구 사항 (NFR)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 읽기 권한(`roles/discoveryengine.viewer`, `roles/storage.objectViewer`)만을 요구하며, 불필요한 쓰기 권한을 강제하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 문서 내에 실제 프로젝트 ID, 내부 문서 내용, 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 `( https://... )` 원칙을 준수한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다.

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: Vertex AI Search 데이터 저장소 연계 Cloud Storage 버킷 및 인프라 프로비저닝 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=vertex-search-grounding-validator`
  - `env=sample`
  - `created-by=customer-engineer`
- **기본 모델 및 리전 정책**: Vertex AI Search 데이터 저장소 및 Gemini 그라운딩 추론(`gemini-4-hydrogen`) 호출 리전은 `global`을 기본으로 하며, 원본 Cloud Storage 문서 버킷은 대한민국 서울 리전(`asia-northeast3`) 배치를 권장한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 데이터 저장소/버킷 자동 탐지) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`parse_args`, `detect_project_id`) |
| **BR-02** (원본 대 색인 정합성, 파서, SA 권한 및 그라운딩 진단) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`check_datastore_health`, `validate_grounding_query`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_data`) |
| **BR-04** (델타 재색인, Layout Parser 전환 명령 및 콘솔 가이드) | **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리 안내) | `diagnose.py` (`print_report`, `build_markdown_report`) |
| **BR-05** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | **FR-05** (마크다운 진단 리포트 자동 생성 및 덮어쓰기) | `diagnose.py` (`save_markdown_report`), `report.md` |
| **BR-06** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-06** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 데이터 저장소/버킷 자동 탐지) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (원본 대 색인 정합성, 파서, SA 권한 및 그라운딩 진단) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-02** (비대화형 환경 호환성) |
| **BR-04** (델타 재색인, Layout Parser 전환 명령 및 콘솔 가이드) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |
| **BR-05** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-06** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--bucket`, `--config`, `--datastore`, `--dry-run`, `--location`, `--project`, `--query`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 대상 리소스를 자동 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: 원본 Cloud Storage 문서 수 대비 색인 완료 문서 수 비율, 문서 파서(`DIGITAL_PARSER` 대 `LAYOUT_PARSER`), 청킹 단위, 서비스 에이전트 IAM 권한 및 그라운딩 점수를 평가해 `OK`, `WARNING`, `FAIL`을 산출한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리소스 정리 안내
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 결과 하단에 Google Cloud 콘솔 조치 URL(Bare URL 표준), `gcloud discovery-engine documents import` 델타 재색인 명령어 및 Layout Parser 전환 가이드를 출력한다.

### FR-05: 마크다운 진단 리포트 (`report.md`) 자동 생성 및 덮어쓰기
- **연관 BR**: `BR-05`
- **구현 상세**: 진단 실행 시 터미널 출력과 동일한 색인율, 파서 구성, 그라운딩 신뢰도 및 RAG 개선 처방을 담은 `report.md` 파일을 스크립트 디렉터리 절대 경로에 자동 기록 및 갱신한다.

### FR-06: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-06`
- **구현 상세**: Vertex AI Search 데이터 저장소 연계 인프라 프로비저닝 시 `managed-by=google-cloud-0-to-1`, `scenario=vertex-search-grounding-validator`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `LOCATION` | Vertex AI Search 데이터 저장소 위치 | `global` |
| `DATASTORE_ID` | 점검 대상 Discovery Engine 데이터 저장소 ID | 미지정 시 프로젝트 내 데이터 저장소 자동 탐지 |
| `SOURCE_GCS_BUCKET` | 원본 문서 수 비교 대상 Cloud Storage 버킷 이름 | 미지정 시 데이터 저장소 연결 소스 또는 선택 생략 |
| `TEST_QUERY` | 그라운딩 신뢰도 검증용 프로브 질의 문자열 | `'2026 클라우드 보안 정책 가이드라인'` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값 (location=global)`

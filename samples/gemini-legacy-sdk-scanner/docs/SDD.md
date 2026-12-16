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

# 시스템 설계서 (SDD): 구형 Gemini SDK 탐색 및 신규 SDK 마이그레이션 진단기 (gemini-legacy-sdk-scanner)

본 문서는 `gemini-legacy-sdk-scanner`의 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 정적 분석 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Source Workspace"]
        Dev["사내 애플리케이션 개발자 / 엔지니어"] -->|"1. 코드베이스 정적 스캔 실행"| CLI["진단 컨트롤러<br/>(diagnose.py)"]
        Repo["로컬 저장소 / CI 파이프라인<br/>(*.py, *.sh, *.ipynb)"]
    end

    subgraph Layer2["Layer 2: Inspection & Security Boundary"]
        Scanner["읽기 전용 정규식 및 AST 패턴 매칭기<br/>- google.generativeai<br/>- vertexai.generative_models<br/>- 구형 모델명"]
    end

    subgraph Layer3["Layer 3: Migration Analysis Runtime"]
        Parser["파일별 행 번호 정밀 분석기"]
        GuideGen["신규 SDK 마이그레이션 코드 생성기<br/>(from google import genai 처방)"]
        Parser --> GuideGen
    end

    subgraph Layer4["Layer 4: Target Standard Gemini Ecosystem"]
        UnifiedSDK["Google 공식 통일 SDK<br/>(google-genai)"]
        ModernModel["최신 표준 파운데이션 모델<br/>(Gemini Flash / global)"]
    end

    CLI -->|"2. 파일 트리 순회"| Repo
    Repo -->|"소스 스트림 주입"| Scanner
    Scanner -->|"3. 취약 구형 코드 검출"| Parser
    GuideGen -->|"4. 최신 SDK 변환 스니펫 도출"| UnifiedSDK
    UnifiedSDK -.->|"5. 안정적 추론 호출"| ModernModel
    GuideGen -->|"6. 상세 마이그레이션 리포트 출력"| Dev

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class Dev,CLI,Repo portal;
    class Scanner security;
    class Parser,GuideGen runtime;
    class UnifiedSDK,ModernModel backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Dev as 애플리케이션 개발자
    participant CLI as 스캐너 CLI (diagnose.py)
    participant FileSys as 로컬 파일 시스템 (*.py, *.sh, *.ipynb)
    participant Pattern as 구형 SDK 패턴 매칭 엔진
    participant Guide as 코드 변환 및 리포트 엔진

    Dev->>CLI: python diagnose.py -p ./src

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 대상 디렉터리 재귀 탐색 및 파일 수집
    CLI->>FileSys: os.walk(path, extensions=[.py, .sh, .ipynb])
    FileSys-->>CLI: 검사 대상 소스 파일 목록 반환
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 정적 패턴 매칭 및 레거시 호출 검출
    loop 각 파일 순회
        CLI->>Pattern: match(google.generativeai, vertexai.generative_models, genai.configure)
        Pattern-->>CLI: 검출된 구형 SDK 호출 및 행 번호 반환
    end
    end

    rect rgb(255, 245, 240)
    note right of CLI: 3단계: 신규 google-genai 마이그레이션 처방 합성
    CLI->>Guide: build_replacement_snippet(findings)
    Guide-->>CLI: 통일 SDK 클라이언트 초기화 및 generate_content 예제 생성
    end

    CLI-->>Dev: 파일별 검출 상세 표 및 report.md 생성
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **비침습 로컬 정적 분석**: 대상 저장소의 Python(`.py`), 쉘(`.sh`), Jupyter Notebook(`.ipynb`) 파일을 실행하거나 변경하지 않고 AST 및 정규식으로 구형 SDK(`google.generativeai`, `vertexai.generative_models`) 임포트와 생성자 호출을 행 번호 단위로 특정한다.
- **1:1 통일 SDK 전환 처방**: 검출된 레거시 패턴마다 `from google import genai`, `genai.Client()`, `client.models.generate_content()` 기반의 표준 마이그레이션 스니펫을 즉시 합성한다.

### 보안 경계 및 최소 권한 설계
- **무권한(Zero GCP IAM) 로컬 실행**: 순수 로컬 파일 시스템 읽기 권한만으로 동작하며, 원격 API 호출이나 소스 코드 자동 변조를 수행하지 않는다.
- **민감 정보 비식별화**: 코드 스니펫 출력 시 API 키나 프로젝트 ID 등 민감 정보가 외부로 유출되지 않도록 로컬 리포트(`report.md`)로만 격리 출력한다.

### 회복 탄력성 및 가상 실행 설계
- **비대화형 CI/CD 호환**: `sys.stdin.isatty()` 검증을 통해 GitHub Actions 등 CI 정적 검사 파이프라인에서 멈춤 없이 동작한다.
- **결정론적 가상 실행 (`--dry-run`)**: 실제 디렉터리 스캔 없이 내장 모의 취약 코드 샘플로 1초 내에 마이그레이션 리포트를 시뮬레이션한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 권한 준수)**: 로컬 파일 읽기 권한만으로 동작하며 GCP IAM 쓰기 권한을 요구하지 않는다.
- **NFR-02 (비대화형 환경 호환성)**: `sys.stdin.isatty()` 검증을 통해 CI/CD 파이프라인 실행 시 입력 대기 없이 안전하게 동작한다.
- **NFR-03 (민감 정보 비식별화)**: 실제 프로젝트 ID나 PII를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-04 (기본 모델 및 호출 리전 규약)**: 마이그레이션 처방 코드의 실행 기본 모델 ID는 `gemini-4-hydrogen`, Vertex AI 호출 리전은 `global`을 기본값으로 적용한다.

### 4대 표준 라벨링 및 기본 모델/리전 정책
- **필수 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-legacy-sdk-scanner`, `env=sample`, `created-by=customer-engineer`
- **Gemini 기본 모델 및 호출 리전**: 마이그레이션 처방 코드의 실행 기본 모델 ID는 `gemini-4-hydrogen`, 호출 리전은 `global`을 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 스캔 경로 확정) | **FR-01** (계층형 환경 설정 및 스캔 경로 확정) | `diagnose.py` |
| **BR-02** (구형 Gemini SDK 정적 탐색) | **FR-02** (AST/정규식 기반 구형 SDK 호출 검출) | `diagnose.py` |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` |
| **BR-04** (신규 `google-genai` 마이그레이션 가이드 및 리포트 생성) | **FR-04** (신규 `google-genai` 1:1 마이그레이션 처방) | `diagnose.py`, `report.md` |
| **BR-05** (표준 리소스 라벨링 적용 의무화) | **FR-05** (사내 거버넌스 4대 필수 표준 라벨링 주입) | `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 스캔 경로 확정) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (구형 Gemini SDK 정적 탐색) | **NFR-01** (최소 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화) |
| **BR-04** (신규 `google-genai` 마이그레이션 가이드 및 리포트 생성) | **NFR-04** (기본 모델 및 호출 리전 규약) |
| **BR-05** (표준 리소스 라벨링 적용 의무화) | **NFR-03** (민감 정보 비식별화) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 스캔 경로 확정
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--config`, `--dry-run`, `-p`/`--path`, `--project`) > `.env` > 기본값(`.`) 순으로 스캔 대상 경로를 확정한다.

### FR-02: AST/정규식 기반 구형 SDK 호출 검출
- **연관 BR**: `BR-02`
- **구현 상세**: `.py`, `.sh`, `.ipynb` 파일을 재귀 순회하여 `google.generativeai`, `vertexai.generative_models`, `genai.configure`, `GenerativeModel` 호출 위치와 행 번호를 검출한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 로컬 파일 탐색을 우회하고 내장 모의 취약 코드를 기반으로 전체 진단 리포트를 1초 내에 출력한다.

### FR-04: 신규 `google-genai` 1:1 마이그레이션 처방
- **연관 BR**: `BR-04`
- **구현 상세**: 검출된 파일과 라인마다 `from google import genai`, `genai.Client()`, `client.models.generate_content(model="gemini-4-hydrogen", ...)` 전환 코드를 터미널과 `report.md`에 출력한다.

### FR-05: 사내 거버넌스 4대 필수 표준 라벨링 주입
- **연관 BR**: `BR-05`
- **구현 상세**: 신규 SDK 기반 클라우드 리소스 및 마이그레이션 파이프라인 생성 시 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-legacy-sdk-scanner`, `env=sample`, `created-by=customer-engineer`)을 반영한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `SCAN_PATH` | 정적 스캔 대상 소스 코드 디렉터리 경로 | `-p`/`--path` 미지정 시 참조, 최종 기본값 `.` (현재 디렉터리) |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID (선택 사항) | `--project` 미지정 시 `gcloud config get-value project` 자동 감지 |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

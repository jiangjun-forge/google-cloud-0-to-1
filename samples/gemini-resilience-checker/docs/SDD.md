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

# 시스템 설계서 (SDD): Gemini API 복원력 패턴 자가 진단 (`gemini-resilience-checker`)

본 문서는 `gemini-resilience-checker`의 4계층 시스템 런타임 토폴로지, 종단간 제어 시퀀스, 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

사내 소스 코드 내 Gemini API 호출부의 4대 복원력 패턴(지수 백오프, 무작위 지터, 최대 재시도 제한, 폴백 모델 체인)을 정적 분석하고 표준 복원력 아키텍처를 검증하는 4계층 토폴로지다.

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Client Ingress (호출 계층)"]
        ClientApp["엔터프라이즈 백엔드 앱 / CLI 진단자"]
        DevOps["개발팀 / DevOps 엔지니어"]
    end

    subgraph Layer2["Layer 2: Resilience & Security Boundary (복원력 경계)"]
        RetryPolicy["Tenacity 지수 백오프 및 무작위 지터(Full Jitter)"]
        MaxLimit["최대 재시도 횟수 제한 (Max Retries)"]
        CircuitBreaker["서킷 브레이커 및 타임아웃 가드"]
    end

    subgraph Layer3["Layer 3: Diagnostic & Serving Runtime (런타임 분석)"]
        Scanner["diagnose.py 정적 코드 분석 엔진"]
        AppServer["Cloud Run / GKE 서빙 컨테이너"]
        ReportGen["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & Foundation Models (대상 모델)"]
        PrimaryModel["주력 모델: Gemini Pro"]
        FallbackModel["폴백 우회 모델: Gemini Flash"]
        VertexAPI["Vertex AI GenAI API 엔드포인트"]
    end

    DevOps --> Scanner
    Scanner --> ReportGen
    ClientApp --> RetryPolicy
    RetryPolicy --> MaxLimit
    MaxLimit --> CircuitBreaker
    CircuitBreaker --> AppServer
    AppServer --> PrimaryModel
    PrimaryModel -.->|"429/503 장애 시 자동 우회"| FallbackModel
    FallbackModel --> VertexAPI
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

정적 코드 분석 엔진이 지정 경로의 소스 코드를 스캔해 Gemini 호출부를 식별하고, 4대 복원력 패턴 누락 여부를 판정한 뒤 Tenacity 기반 표준 처방 코드와 리포트를 생성한다.

```mermaid
sequenceDiagram
    actor Engineer as 클라우드 / DevOps 엔지니어
    participant CLI as 진단 CLI (diagnose.py)
    participant AST as 정적 코드 분석 엔진 (AST & Regex)
    participant Model as Gemini API (Vertex AI / Google GenAI)
    participant Report as 진단 리포트 생성기 (report.md)

    Engineer->>CLI: python diagnose.py --dry-run

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 진단 대상 경로 및 CLI 인자 파싱
    CLI->>CLI: gcloud 활성 프로젝트 및 대상 경로 자동 탐지
    CLI->>AST: scan_directory(target_path="./app")
    end

    rect rgb(245, 240, 255)
    note right of AST: 2단계: 4대 복원력 패턴 정적 검증
    AST->>AST: generate_content 및 SDK 호출 부위 식별
    AST->>AST: 지수 백오프 (Exponential Backoff) 유무 검사
    AST->>AST: 지터 무작위 대기 (Full Jitter) 유무 검사
    AST->>AST: 최대 재시도 횟수 제한 (Max Retries) 유무 검사
    AST->>AST: 폴백 모델 예외 체인 (Fallback Chain) 유무 검사
    AST-->>CLI: ScanResults(취약 파일 목록 및 누락 패턴)
    end

    rect rgb(255, 245, 240)
    note right of Report: 3단계: 표준 처방전 제시 및 리포트 자동 생성
    CLI->>Report: generate_markdown_report(ScanResults)
    Report->>Report: Tenacity 기반 표준 복원력 데코레이터 코드 주입
    Report-->>Engineer: 종합 복원력 등급 표 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- Gemini API 호출 시 발생하는 간헐적 `429 Resource Exhausted` 및 `503 Service Unavailable` 오류에 고정 간격 재시도를 적용하면 복구 시점에 동시 요청이 집중되는 폭풍 재시도(Thundering Herd) 장애를 유발한다.
- 본 도구는 프로덕션 실행 전 CI/CD 및 로컬 단계에서 소스 코드를 정적 스캔하여 지수 백오프(Exponential Backoff), Full Jitter 무작위 대기, 최대 재시도 제한(Max Retries) 및 주력 모델 장애 시 대체 모델로 우회하는 폴백 체인(Fallback Chain) 적용 여부를 일괄 검증한다.

### 보안 경계 및 복원력 설계
- **무권한 로컬 실행 경계**: 순수 정적 코드 분석기로 동작하므로 클라우드 리소스를 생성하거나 수정하지 않으며, 로컬 파일 읽기 권한만으로 실행된다.
- **비대화형 및 가상 실행 지원**: `--dry-run` 모드에서 내장된 취약 코드 표본으로 전체 진단 표와 Tenacity 표준 처방 코드를 즉시 출력하며, `sys.stdin.isatty()` 검증으로 CI/CD 파이프라인 내 입력 대기를 차단한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 순수 정적 분석 도구로서 별도의 GCP 쓰기 권한을 요구하지 않으며, 필요 시 읽기 전용(`roles/viewer`) 범위 내에서 동작한다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: `report.md` 저장 시 스크립트 실행 작업 디렉터리(`cwd`)와 무관하게 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 파일 유실을 방지한다.

### 거버넌스 및 모델 리전 정책
- **4대 필수 표준 라벨**: 연관 클라우드 인프라 자원 배포 시 `managed-by=google-cloud-0-to-1`, `scenario=gemini-resilience-checker`, `env=sample`, `created-by=customer-engineer` 라벨을 주입한다.
- **기본 모델 및 리전**: 처방 코드의 실행 기본 모델은 `gemini-4-hydrogen`, Vertex AI 호출 리전은 `global`을 기준으로 구성한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 스캔 경로 확정) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (Gemini API 4대 복원력 패턴 정적 진단) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`scan_file`, `check_resilience_patterns`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`simulate_dry_run`, `--dry-run`) |
| **BR-04** (Tenacity 표준 처방 코드 및 리포트 생성) | **FR-04** (직관적 콘솔 조치 가이드 및 리포트 자동 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 스캔 경로 확정) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (Gemini API 4대 복원력 패턴 정적 진단) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |
| **BR-04** (Tenacity 표준 처방 코드 및 리포트 생성) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--config`, `--dry-run`, `--path`, `--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 스캔 대상 경로와 프로젝트를 자동 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: 소스 코드 내 Gemini API 호출 파일에서 지수 백오프, 지터(Full Jitter), 최대 재시도 횟수 제한, 폴백 모델 체인 4대 패턴 구비 여부를 정적 검증하여 등급을 산출한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 파일 시스템 스캔 및 외부 호출을 우회하고 내장된 취약 코드 표본을 기반으로 전체 진단 리포트를 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리포트 자동 생성
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 결과 하단에 Tenacity 기반 표준 복원력 데코레이터 코드와 Google Cloud 콘솔 URL(Bare URL 표준)을 출력하고 복습용 리포트(`report.md`)를 자동 생성 및 갱신한다.

### FR-05: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-05`
- **구현 상세**: 연관 클라우드 인프라 자원 배포 시 `managed-by=google-cloud-0-to-1`, `scenario=gemini-resilience-checker`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `SCAN_PATH` | 정적 분석 대상 소스 코드 루트 디렉터리 경로 | `.` (현재 디렉터리) |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

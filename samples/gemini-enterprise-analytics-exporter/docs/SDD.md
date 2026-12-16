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

# 시스템 설계서 (SDD): Gemini Enterprise 사용자 채택률 분석 및 유휴 라이선스 회수 진단기 (`gemini-enterprise-analytics-exporter`)

본 문서는 전사 배포된 Gemini Enterprise 라이선스의 부서 및 사용자별 활성도 지표를 추출하여 BigQuery 적재 스키마로 가공하고 미사용 유휴 라이선스 회수 대상을 분석하는 시스템 아키텍처, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 규약을 정의한다. 비즈니스 배경은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["1. 사용자 인터랙션 계층 (User Interaction)"]
        FinOpsUser["사내 IT 어드민 / FinOps 담당자"] -->|"1. 라이선스 최적화 진단 실행"| CLI["진단 컨트롤러<br/>(diagnose.py)"]
        Dashboard["Looker Studio / 대시보드"]
    end

    subgraph Layer2["2. 보안 및 IAM 경계 (Security & IAM Boundary)"]
        IAMCheck["최소 권한 격리<br/>- roles/bigquery.dataEditor<br/>- roles/bigquery.jobUser<br/>- roles/logging.viewer"]
    end

    subgraph Layer3["3. 분석 런타임 계층 (Analysis Runtime & Processing)"]
        Engine["진단 및 지표 가공 엔진<br/>(사용자별 채택률 분류 & 30일 유휴 탐지)"]
        DDLGen["BigQuery DDL 스키마 합성기<br/>(파티션 및 클러스터링 최적화)"]
        Engine --> DDLGen
    end

    subgraph Layer4["4. 대상 백엔드 서비스 계층 (Target Backend Services)"]
        Logs[("Cloud Logging / Audit Logs<br/>(Discovery Engine 대화 감사 로그)")]
        BQ[("BigQuery 웨어하우스<br/>(gemini_analytics.user_adoption_daily)")]
        AdminAPI["Cloud Identity / Workspace<br/>(라이선스 할당/회수 콘솔)"]
    end

    CLI -->|"2. 권한 인가 확인"| IAMCheck
    IAMCheck -->|"3. 활동 로그 추출"| Logs
    Logs -->|"로그 스트림 주입"| Engine
    DDLGen -->|"4. 정형 테이블 생성 및 적재"| BQ
    Engine -->|"5. 유휴 라이선스 회수 명령 생성"| AdminAPI
    BQ -.->|"시각화 데이터 소스"| Dashboard

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class FinOpsUser,CLI,Dashboard portal;
    class IAMCheck security;
    class Engine,DDLGen runtime;
    class Logs,BQ,AdminAPI backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Admin as 사내 IT 어드민 / FinOps 담당자
    participant CLI as 진단 CLI (diagnose.py)
    participant Logs as Cloud Logging / Audit Logs
    participant Engine as 지표 분류 및 분석 엔진
    participant BQ as BigQuery (gemini_analytics)
    participant IDP as Cloud Identity / Workspace API

    Admin->>CLI: python diagnose.py --project PROJ_ID --threshold-days 30

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: Gemini Enterprise 활동 로그 수집
    CLI->>Logs: searchLogEntries(protoPayload.serviceName="discoveryengine.googleapis.com")
    Logs-->>CLI: 사용자별 프롬프트 호출 및 타임스탬프 반환
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 사용자별 활동성 분류 및 유휴 라이선스 탐지
    CLI->>Engine: analyze_user_activity(logs, threshold=30)
    Engine->>Engine: 활동 등급 분류 (High, Moderate, Low, Dormant)
    Engine->>Engine: 30일 이상 미사용(0 프롬프트) 계정 선별 및 비용 누수 산출
    Engine-->>CLI: 부서별 채택률 통계 및 회수 대상 명단 반환
    end

    rect rgb(255, 245, 240)
    note right of CLI: 3단계: BigQuery 파티션 테이블 DDL 합성 및 조치 가이드 생성
    CLI->>BQ: generate_ddl(partition_by=DATE, cluster_by=department)
    BQ-->>CLI: 표준 BigQuery DDL 및 bq mk 스크립트 도출
    CLI->>IDP: generate_license_reclaim_commands(dormant_users)
    IDP-->>CLI: gcloud/Admin SDK 라이선스 회수 명령어 도출
    end

    CLI-->>Admin: 전사 FinOps 종합 리포트 및 report.md 생성
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

- **핵심 설계 원리 (Core Design Rationale)**: 전사 배포된 Gemini Enterprise 라이선스의 투자 수익률(ROI)과 유휴 비용 누수를 정량화하려면 사용자별 프롬프트 빈도 및 활성 일수를 지속 적재하는 파이프라인이 필요하다. 본 도구는 `discoveryengine.googleapis.com` 감사 로그 기반으로 활동 등급(`High`, `Moderate`, `Low`, `Dormant`)을 분류하고, `DATE(snapshot_timestamp)` 파티셔닝과 `department, activity_tier` 클러스터링이 적용된 BigQuery DDL과 유휴 계정 회수 가이드를 생성한다.
- **보안 및 최소 권한 경계**: BigQuery 적재 및 조회에는 `roles/bigquery.dataEditor`, `roles/bigquery.jobUser`를, 로그 분석에는 `roles/logging.viewer`를 요구한다. 실제 라이선스 회수는 Google Workspace Admin Console에서 관리자가 최종 확인 후 집행하도록 분리한다.
- **복원력 및 폴백 설계**: `--dry-run` 모드에서 외부 API 호출 없이 사전 정의된 부서별 시뮬레이션 데이터로 1초 이내에 채택률 매트릭스와 비용 절감 추산 리포트를 생성한다. 비대화형 환경(`not sys.stdin.isatty()`)에서도 입력 대기 없이 기본 임계 일수(30일)와 좌석 단가(USD 30.0)를 적용한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 권한(`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`, 선택 시 `roles/logging.viewer` 및 Reports API 읽기 권한)만을 요구하며 실제 라이선스 회수를 자동 집행하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 기본 리포트 내에 실제 프로젝트 ID나 실명 이메일을 하드코딩하지 않고 `sample-project-id`, `example.com` 가명만 사용하며, 모든 외부 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-04 (기본 리전 규약 준수)**: BigQuery 분석 데이터세트 기본 배포 리전으로 대한민국 서울 리전(`asia-northeast3`)을 준수한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 설정 및 분석 파라미터 자동 탐지) | **FR-01** (계층형 설정 및 임계치, 단가, BigQuery 파싱) | `diagnose.py` |
| **BR-02** (활동 등급 분류 및 유휴 라이선스 산출) | **FR-02** (4단계 활동 등급 및 월간 절감액 집계) | `diagnose.py` |
| **BR-03** (BigQuery 파티셔닝/클러스터링 DDL 합성) | **FR-03** (`DATE` 파티션 및 부서 클러스터링 DDL 생성) | `diagnose.py` |
| **BR-04** (가상 실행 기반 무과금 사전 검증) | **FR-04** (`--dry-run` 시뮬레이션 스모크 모드) | `diagnose.py` |
| **BR-05** (자동화 파이프라인용 JSON 출력) | **FR-05** (`--json` 구조화 표준 출력) | `diagnose.py` |
| **BR-06** (회수 콘솔 가이드 및 `report.md` 생성) | **FR-06** (Workspace 콘솔 Bare URL 및 `report.md` 생성) | `diagnose.py`, `report.md` |
| **BR-07** (BigQuery 데이터세트 4대 표준 라벨링 준수) | **FR-07** (`bq mk` 및 리소스 4대 표준 라벨 주입) | `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 설정 및 분석 파라미터 자동 탐지) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (활동 등급 분류 및 유휴 라이선스 산출) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (BigQuery 파티셔닝/클러스터링 DDL 합성) | **NFR-04** (기본 리전 규약 준수) |
| **BR-04** (가상 실행 기반 무과금 사전 검증) | **NFR-03** (민감 정보 비식별화) |
| **BR-05** (자동화 파이프라인용 JSON 출력) | **NFR-02** (비대화형 환경 호환성) |
| **BR-06** (회수 콘솔 가이드 및 `report.md` 생성) | **NFR-03** (민감 정보 비식별화) |
| **BR-07** (BigQuery 데이터세트 4대 표준 라벨링 준수) | **NFR-04** (기본 리전 규약 준수) |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

### FR-01: 계층형 환경 설정 및 분석 파라미터 파싱
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--project`, `--dataset`, `--table`, `--threshold-days`, `--seat-cost`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 분석 대상 프로젝트, 임계 일수(기본 30일) 및 좌석 단가(기본 USD 30.0)를 확정한다.

### FR-02: 사용자별 4단계 활동 등급 분류 및 유휴 라이선스 회수 집계
- **연관 BR**: `BR-02`
- **구현 상세**: 사용자별 활성 일수, 프롬프트 횟수, 토큰 소비량을 집계하여 4단계 활동 등급(`High`, `Moderate`, `Low`, `Dormant`)으로 분류하고 임계 일수 초과 미사용 계정 명단과 월간 절감액을 산출한다.

### FR-03: BigQuery 파티셔닝 및 클러스터링 적재 DDL 생성
- **연관 BR**: `BR-03`
- **구현 상세**: 지정된 데이터세트와 테이블명을 반영해 `DATE(snapshot_timestamp)` 파티셔닝과 `department, activity_tier` 클러스터링이 적용된 BigQuery 적재 DDL을 자동 생성한다.

### FR-04: 가상 실행(`--dry-run`) 시뮬레이션 스모크 모드
- **연관 BR**: `BR-04`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 부서별 시뮬레이션 데이터를 기반으로 1초 내에 채택률 매트릭스와 회수 대상을 산출한다.

### FR-05: 자동화 파이프라인용 JSON 구조화 출력
- **연관 BR**: `BR-05`
- **구현 상세**: `--json` 플래그 지정 시 부서별 채택률, `Dormant` 회수 대상 배열 및 월간 절감액 필드를 유효한 UTF-8 JSON 문자열로 표준 출력한다.

### FR-06: 라이선스 회수 콘솔 가이드 및 `report.md` 생성
- **연관 BR**: `BR-06`
- **구현 상세**: Google Workspace 관리 콘솔 URL(Bare URL 표준), 라이선스 회수 명령어 가이드 및 전사 FinOps 채택률 분석 표를 터미널과 `report.md`에 저장한다.

### FR-07: BigQuery 데이터세트 4대 표준 라벨 주입
- **연관 BR**: `BR-07`
- **구현 상세**: BigQuery 데이터세트 생성(`bq mk`) 및 리소스 안내 명령어에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-analytics-exporter`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 GCP 프로젝트 ID | `--project` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `BQ_DATASET_ID` | BigQuery 적재 데이터세트명 | `--dataset` > `.env` > 기본값 `gemini_analytics` |
| `BQ_TABLE` | BigQuery 적재 테이블명 | `--table` > `.env` > 기본값 `user_adoption_metrics` |
| `INACTIVITY_DAYS_THRESHOLD` | 유휴 라이선스 미사용 판정 기준 일수 | `--threshold-days` > `.env` > 기본값 `30` |
| `SEAT_COST_USD` | 라이선스 1좌석당 월간 단가(USD) | `--seat-cost` > `.env` > 기본값 `30.0` |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

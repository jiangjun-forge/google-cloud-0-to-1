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

# 시스템 설계서 (SDD): Gemini Enterprise 프롬프트 마이너 (gemini-enterprise-prompt-miner)

본 문서는 `gemini-enterprise-prompt-miner`의 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 임베딩 및 군집화 설계 원리, 프라이버시 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User Interaction & Log Source"]
        GE["Gemini Enterprise app<br/>(웹 대화창 /r/agents)"]
        Admin["사내 IT 관리자 / 아키텍트"] -->|"1. 3R 업무 발굴 실행"| CLI["프롬프트 마이너<br/>(diagnose.py)"]
    end

    subgraph Layer2["Layer 2: Privacy & Security Boundary"]
        PII["인라인 PII 살균 엔진<br/>(주민번호, 계좌, 전화번호, 이메일, 카드, IP)"]
        ANON["임직원 가명화<br/>(SHA-256 솔트 해시 emp-xxxx)"]
        PII --> ANON
    end

    subgraph Layer3["Layer 3: Analytics Runtime & Auto-K Engine"]
        SESS["멀티 턴 세션 묶음 정제기<br/>(session_id 기준 워크플로우 병합)"]
        AUTOK["자율 적응형 K-Means++<br/>(Auto-K 모수 적응 및 3R 자산화 매핑)"]
        REPORT["표준 분석 리포트<br/>(report.md)"]
        CLI --> SESS
        SESS --> PII
        AUTOK --> REPORT
    end

    subgraph Layer4["Layer 4: Target Backend & BigQuery ML"]
        LOG["Cloud Logging<br/>(Discovery Engine DATA_READ)"]
        BQ["BigQuery 감사 데이터셋<br/>(cloudaudit_googleapis_com_data_access)"]
        BQML["BigQuery 내장 임베딩<br/>(ML.GENERATE_EMBEDDING / gemini-embedding-001)"]
        GE --> LOG
        LOG --> BQ
        BQ --> SESS
        ANON --> BQML
        BQML --> AUTOK
    end

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class GE,Admin,CLI portal;
    class PII,ANON security;
    class SESS,AUTOK,REPORT runtime;
    class LOG,BQ,BQML backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    autonumber
    actor Admin as 사내 IT 관리자 / 아키텍트
    participant CLI as diagnose.py (프롬프트 마이너)
    participant BQ as BigQuery (cloudaudit 감사 로그)
    participant BQML as BigQuery ML (ML.GENERATE_EMBEDDING)

    Admin->>CLI: python diagnose.py --project=<ID> [--clusters=auto]
    alt --dry-run 플래그 또는 인증 부재
        CLI->>CLI: 내장 모의 질의(49건, 24개 세션) 로드
    else 실제 환경 실행
        CLI->>BQ: cloudaudit_googleapis_com_data_access 세션 쿼리
        BQ-->>CLI: 사용자 질의 텍스트 및 session_id 반환
    end

    CLI->>CLI: 인라인 PII 마스킹 (주민번호/계좌/전화번호 등) 및 사용자 가명화 (emp-xxxx)
    CLI->>CLI: 멀티 턴 세션 묶음 처리 (단일 업무 워크플로우 단위 병합)
    CLI->>CLI: 자율 적응형 군집 수 도출 (Auto-K)
    CLI->>BQML: ML.GENERATE_EMBEDDING 내장 SQL 호출 (512차원 MRL)
    BQML-->>CLI: 세션별 고차원 임베딩 벡터 반환
    CLI->>CLI: K-Means++ 군집화 및 동적 3R 자산화 매핑
    CLI->>Admin: 도구/에이전트 전환 파이프라인 대시보드 출력 및 report.md 저장
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **한국어 및 다국어 통합 MRL 임베딩 (`gemini-embedding-001`)**: BigQuery `ML.GENERATE_EMBEDDING` SQL 단일 파이프라인으로 한국어 교착어 형태소와 도메인 어휘를 의미 손실 없이 벡터화하며, 외부 벡터 DB나 별도 SDK 의존성을 배제한다.
- **512차원 스위트 스폿 (MRL 차원 최적화)**: 저차원(128~256차원)의 과도한 응집(Over-cohesion)과 3072 풀 차원의 과도한 분산(Over-dispersion)을 피하고, 군집 간 분리도와 군집 내 응집도가 균형을 이루는 512차원으로 사내 마이크로 업무를 10~30개 단위로 정밀 분화한다.
- **멀티 턴 세션 묶음 처리**: 2~3턴 후속 질의가 단편적으로 쪼개져 잡음 군집으로 왜곡되는 현상을 방지하기 위해 `session_id` 기준으로 단일 대화 스레드를 하나의 업무 컨텍스트로 병합한다.

### 프라이버시 보안 경계
- **인라인 무손실 PII 살균**: 전처리 단계에서 주민등록번호, 계좌번호, 휴대전화번호, 이메일, 신용카드, IP 주소를 정규식 엔진으로 선제 마스킹한다.
- **임직원 비식별 가명화**: 사용자 이메일을 SHA-256 솔트 해시 가명(`emp-xxxx`)으로 치환하여 보고서 및 터미널 출력에 개인 식별 정보가 노출되지 않도록 격리한다.
- **읽기 전용 최소 권한**: BigQuery 감사 테이블 조회(`roles/bigquery.dataViewer`, `roles/bigquery.jobUser`)와 원격 임베딩 호출(`roles/aiplatform.user`)만 요구한다.

### 회복 탄력성 및 가상 실행 설계
- **원격 모델 및 테이블 부재 시 자동 폴백**: BigQuery 원격 임베딩 모델이 미생성 상태이면 내장 결정론적 직교 시뮬레이션 벡터 생성기로 전환하며, 감사 로그 테이블이 부재하면 모의 데이터셋(49건, 24개 세션)으로 안전하게 폴백한다.
- **결정론적 가상 실행 (`--dry-run`)**: GCP API 호출 없이 `sample-project-id` 가명과 모의 데이터셋으로 전체 Auto-K 군집화 및 3R 자산화 보고서를 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (순수 Python 단일 실행 및 최소 권한 준수)**: 외부 쉘 래퍼나 상주 인프라 없이 `python diagnose.py` 단일 실행으로 동작하며, 읽기 전용 최소 권한(`roles/bigquery.dataViewer`, `roles/bigquery.jobUser`, `roles/aiplatform.user`)만 요구한다.
- **NFR-02 (인라인 PII 보호 및 임직원 가명화)**: 6대 PII 정규식 마스킹 및 임직원 계정 `emp-xxxx` 솔트 해시 치환을 기본 활성화하며 원문 PII를 출력하지 않는다.
- **NFR-03 (결정론적 가상 실행 및 미구성 폴백)**: `--dry-run` 및 오프라인, 원격 모델 미구성 환경에서도 `sample-project-id` 가명과 결정론적 폴백으로 중단 없이 `report.md`를 생성한다.
- **NFR-04 (기본 임베딩 모델 및 리전 규약 준수)**: BigQuery 원격 임베딩 모델 `gemini-embedding-001` 및 BigQuery 데이터셋 기본 배포 리전 `asia-northeast3` 표준을 준수한다.

### 4대 표준 라벨링 및 기본 모델/리전 정책
- **필수 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-prompt-miner`, `env=sample`, `created-by=customer-engineer`
- **기본 임베딩 모델 및 리전**: BigQuery 원격 임베딩 모델은 `gemini-embedding-001`, BigQuery 데이터셋 기본 리전은 `asia-northeast3`를 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (프롬프트 로그 수집 및 멀티 턴 세션 묶음) | **FR-01** (`cloudaudit_googleapis_com_data_access` 세션 병합 쿼리) | `diagnose.py` |
| **BR-02** (인라인 PII 마스킹 및 임직원 비식별화) | **FR-02** (6대 PII 정규식 살균 및 `emp-xxxx` 솔트 해시) | `diagnose.py` |
| **BR-03** (BigQuery 단일 내장 임베딩 파이프라인) | **FR-03** (`ML.GENERATE_EMBEDDING` + `gemini-embedding-001`) | `diagnose.py` |
| **BR-04** (자율 적응형 Auto-K 마이크로 업무 군집화) | **FR-04** (Auto-K 결정식 및 K-Means++ 코사인 군집화) | `diagnose.py` |
| **BR-05** (3R 기반 에이전트/스킬 전환 대시보드) | **FR-05** (자산 유형 매핑 및 `report.md` 생성) | `diagnose.py`, `report.md` |
| **BR-06** (BigQuery 데이터셋 4대 표준 라벨링) | **FR-06** (BigQuery 데이터셋 및 가이드 4대 표준 라벨 주입) | `diagnose.py`, `report.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (프롬프트 로그 수집 및 멀티 턴 세션 묶음) | **NFR-01** (순수 Python 단일 실행 및 최소 권한) |
| **BR-02** (인라인 PII 마스킹 및 임직원 비식별화) | **NFR-02** (인라인 PII 보호 및 임직원 가명화) |
| **BR-03** (BigQuery 단일 내장 임베딩 파이프라인) | **NFR-04** (기본 임베딩 모델 및 리전 규약) |
| **BR-04** (자율 적응형 Auto-K 마이크로 업무 군집화) | **NFR-03** (결정론적 가상 실행 및 미구성 폴백) |
| **BR-05** (3R 기반 에이전트/스킬 전환 대시보드) | **NFR-03** (결정론적 가상 실행 및 미구성 폴백) |
| **BR-06** (BigQuery 데이터셋 4대 표준 라벨링) | **NFR-04** (기본 임베딩 모델 및 리전 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: BigQuery 감사 로그 수집 및 멀티 턴 세션 묶음 쿼리
- **연관 BR**: `BR-01`
- **구현 상세**: 대상 테이블 `<PROJECT_ID>.<DATASET>.cloudaudit_googleapis_com_data_access`에서 `session_id` 기준으로 최근 `DAYS` 기간의 Discovery Engine 질의를 시간순 병합한다:
  ```sql
  SELECT
    JSON_EXTRACT_SCALAR(protopayload_auditlog.requestJson, '$.query') AS query,
    protopayload_auditlog.authenticationInfo.principalEmail AS user_email,
    COALESCE(
      JSON_EXTRACT_SCALAR(protopayload_auditlog.requestJson, '$.conversation'),
      JSON_EXTRACT_SCALAR(protopayload_auditlog.requestJson, '$.sessionId'),
      protopayload_auditlog.authenticationInfo.principalEmail
    ) AS session_id,
    timestamp
  FROM `<PROJECT_ID>.<DATASET>.cloudaudit_googleapis_com_data_access`
  WHERE protopayload_auditlog.serviceName = 'discoveryengine.googleapis.com'
    AND JSON_EXTRACT_SCALAR(protopayload_auditlog.requestJson, '$.query') IS NOT NULL
    AND timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
  ORDER BY session_id, timestamp ASC
  ```

### FR-02: 인라인 PII 마스킹 및 임직원 비식별화
- **연관 BR**: `BR-02`
- **구현 상세**: 주민등록번호, 계좌번호, 휴대전화번호, 이메일, 신용카드, IP 주소를 전처리 단계에서 정규식 살균하고 사용자 계정을 SHA-256 솔트 해시 기반 가명(`emp-xxxx`)으로 치환한다.

### FR-03: BigQuery 단일 내장 임베딩 파이프라인
- **연관 BR**: `BR-03`
- **구현 상세**: `ML.GENERATE_EMBEDDING` SQL 함수와 BigQuery 원격 모델(`gemini-embedding-001`)을 `STRUCT('CLUSTERING' AS task_type, 512 AS output_dimensionality)` 규격으로 호출하며, 원격 모델 부재 시 결정론적 직교 벡터로 폴백한다.

### FR-04: 자율 적응형 Auto-K 및 K-Means++ 코사인 군집화
- **연관 BR**: `BR-04`
- **구현 상세**: 입력 대화 세션 모수에 따라 10~30개 이상의 마이크로 업무 군집으로 동적 분할(`--clusters auto` 또는 정수 지정)하며, K-Means++ 초기화와 정규화 코사인 거리($1.0 - \text{cosine\_similarity}$), 최대 35회 반복 수렴 조건을 적용한다.

### FR-05: 3R 기반 자산 유형 매핑 및 `report.md` 생성
- **연관 BR**: `BR-05`
- **구현 상세**: 각 군집의 반복성, 규칙성, 검색 집약성을 평가하여 `API 연동 도구 (Tool)`, `지식 검색 에이전트 (RAG Agent)`, `자율 복구 에이전트 (Autonomous Agent)` 3대 자산 명세와 추천 시스템 지침 초안을 `report.md`(또는 `--output` 지정 경로)로 생성한다.

### FR-06: BigQuery 데이터셋 및 가이드 4대 표준 라벨 주입
- **연관 BR**: `BR-06`
- **구현 상세**: 연계 BigQuery 데이터셋 생성 및 리소스 안내 명령에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-prompt-miner`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `LOCATION` | BigQuery 데이터세트 리전 | `--location` 미지정 시 참조, 기본값 `asia-northeast3` |
| `BQ_DATASET_ID` | BigQuery 프롬프트 감사 로그 데이터세트 ID | `--dataset` 미지정 시 참조, 기본값 `gemini_logging` |
| `CLUSTERS` | 업무 군집 수 K (`auto` 또는 숫자) | `--clusters` 미지정 시 참조, 기본값 `auto` |
| `DAYS` | 분석 대상 최근 기간 일수 | `--days` 미지정 시 참조, 기본값 `30` |
| `ENABLE_PII_MASKING` | 인라인 PII 마스킹 활성화 여부 | `--no-pii-masking` 미지정 시 기본 활성화 (`true`) |
| `GROUP_MULTI_TURN` | 멀티 턴 세션 묶음 활성화 여부 | `--no-group-sessions` 미지정 시 기본 활성화 (`true`) |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

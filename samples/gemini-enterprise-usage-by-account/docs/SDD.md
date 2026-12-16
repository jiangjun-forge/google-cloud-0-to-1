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

# 시스템 설계서 (SDD): Gemini Enterprise 공식 프롬프트/응답 로깅 및 계정별 사용량 분석기 (gemini-enterprise-usage-by-account)

본 문서는 `gemini-enterprise-usage-by-account`의 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User Interaction"]
        Emp["사내 임직원 (전사 사용자)"]
        Portal["Gemini Enterprise app<br/>(웹 대화창 /r/agents)"]
        Emp --> Portal
    end

    subgraph Layer2["Layer 2: Security & Logging Boundary"]
        AuditPolicy["공식 내장 로깅 정책<br/>(Settings > Audit & Compliance 활성화)"]
        LogRouter["Cloud Logging Router<br/>(프롬프트 및 모델 응답 스트리밍 싱크)"]
        Portal --> AuditPolicy
        AuditPolicy --> LogRouter
    end

    subgraph Layer3["Layer 3: Analytics Runtime & Tooling"]
        Admin["IT / 클라우드 관리자"]
        CLI["진단 분석기<br/>(diagnose.py)"]
        Admin --> CLI
    end

    subgraph Layer4["Layer 4: Target Backend & Storage"]
        Dataset["BigQuery 감사 데이터셋<br/>(gemini_enterprise_logs)"]
        LogTable["파티션 감사 테이블<br/>(cloudaudit.googleapis.com/activity)"]
        LogRouter --> Dataset
        Dataset --> LogTable
        CLI -->|"읽기 전용 집계 쿼리"| Dataset
    end

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class Emp,Portal portal;
    class AuditPolicy,LogRouter security;
    class Admin,CLI runtime;
    class Dataset,LogTable backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Emp as 사내 임직원
    participant Portal as Gemini Enterprise (웹 포털)
    participant LogEngine as 공식 내장 로깅 엔진
    participant BQ as BigQuery 감사 데이터셋
    actor Admin as IT / 클라우드 관리자
    participant CLI as CLI 진단기 (diagnose.py)

    rect rgb(240, 245, 255)
    note right of LogEngine: 1단계: 임직원 프롬프트 질의 및 자동 로깅
    Emp->>Portal: 프롬프트 입력 및 에이전트 대화 질의
    Portal->>LogEngine: Prompt & Response 텍스트 전달
    LogEngine->>BQ: 스트리밍 적재 (user_email, promptToken, latencyMs)
    Portal-->>Emp: 모델 응답 답변 출력
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 계정별 토큰 집계 및 감사 분석
    Admin->>CLI: python diagnose.py --dataset gemini_enterprise_logs --days 7
    CLI->>BQ: POST /jobs/query (파티션 필터 기반 표준 집계 SQL)
    BQ-->>CLI: 사용자별 호출 수, 토큰 소비량, 평균 지연 시간 반환
    CLI->>CLI: 순위 테이블 렌더링 및 report.md 자동 생성
    CLI-->>Admin: 터미널 랭킹 브리핑 및 마크다운 리포트 제공
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **무프록시(Proxy-less) 관리형 로깅**: 별도 중계 프록시 서버나 커스텀 로깅 인프라를 운영하지 않고 Gemini Enterprise app 관리 콘솔의 공식 내장 프롬프트/응답 로깅(Prompt & Response Logging)을 통해 BigQuery로 직접 스트리밍한다.
- **파티션 필터 기반 저비용 집계**: 일자별 파티션 필터(`_TABLE_SUFFIX`)를 적용하여 최근 N일간의 사용자별 호출 횟수, 입력/출력/총 토큰 소비량, 평균 응답 지연 시간을 최소 스캔 비용으로 산출한다.

### 보안 경계 및 최소 권한 설계
- **읽기 전용 BigQuery 최소 권한**: 분석 실행 계정에 `roles/bigquery.dataViewer`와 `roles/bigquery.jobUser`만 부여하여 감사 로그 테이블의 변조 위험을 원천 차단한다.
- **가명화 및 PII 보호**: 가상 실행(`--dry-run`) 시 실제 사내 프로젝트 ID와 사용자 계정이 노출되지 않도록 `sample-project-id` 및 가명 계정을 강제한다.

### 회복 탄력성 및 가상 실행 설계
- **결정론적 가상 실행 (`--dry-run`)**: BigQuery 접속이나 IAM 권한 없이도 0.5초 이내에 표준 집계 SQL과 계정별 토큰 랭킹 시뮬레이션 리포트를 생성한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (순수 Python 단일 실행)**: 외부 쉘 스크립트나 상주 VM 없이 `python diagnose.py` 직접 실행만으로 완결한다.
- **NFR-02 (최소 IAM 권한 준수)**: 분석에 필요한 최소 읽기 권한(`roles/bigquery.dataViewer`, `roles/bigquery.jobUser`)만을 요구한다.
- **NFR-03 (사내 식별 정보 비식별화)**: 코드 및 가상 실행 리포트에 실제 사내 프로젝트 ID나 개인 식별 정보가 노출되지 않도록 가명 처리한다.
- **NFR-04 (기본 리전 및 비대화형 호환성)**: BigQuery 로그 데이터셋 기본 배포 리전은 `asia-northeast3`를 적용하며, `sys.stdin.isatty()` 검증으로 비대화형 CI/CD 환경에서 입력 대기 없이 동작한다.

### 4대 표준 라벨링 및 기본 리전 정책
- **필수 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-usage-by-account`, `env=sample`, `created-by=customer-engineer`
- **기본 리전**: BigQuery 로그 데이터셋 기본 배포 리전은 `asia-northeast3`를 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (공식 내장 로깅 활성화 안내) | **FR-01** (공식 내장 로깅 설정 안내) | `diagnose.py`, `README.md` |
| **BR-02** (계정별 토큰 소모량 집계) | **FR-02** (BigQuery 공식 집계 SQL 생성 및 실행) | `diagnose.py` |
| **BR-03** (가상 실행 스모크 테스트) | **FR-03** (결정론적 가상 실행 스모크 테스트) | `diagnose.py` |
| **BR-04** (표준 마크다운 리포트 자동 생성) | **FR-04** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | `diagnose.py`, `report.md` |
| **BR-05** (표준 리소스 라벨링 적용 의무화) | **FR-05** (사내 거버넌스 4대 필수 표준 라벨링 주입) | `diagnose.py`, `README.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (공식 내장 로깅 활성화 안내) | **NFR-01** (순수 Python 단일 실행) |
| **BR-02** (계정별 토큰 소모량 집계) | **NFR-02** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 스모크 테스트) | **NFR-03** (사내 식별 정보 비식별화) |
| **BR-04** (표준 마크다운 리포트 자동 생성) | **NFR-03** (사내 식별 정보 비식별화) |
| **BR-05** (표준 리소스 라벨링 적용 의무화) | **NFR-04** (기본 리전 및 비대화형 호환성) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: Gemini Enterprise app 공식 내장 로깅 설정 안내
- **연관 BR**: `BR-01`
- **구현 상세**: Gemini Enterprise app 관리 콘솔(`Settings > Audit & Compliance`)에서 BigQuery 직접 내보내기를 활성화하는 절차를 문서 및 리포트에 안내한다.

### FR-02: BigQuery 공식 집계 SQL 생성 및 실행
- **연관 BR**: `BR-02`
- **구현 상세**: 사용자 계정(`user_email`), 요청 수, 입력 토큰, 출력 토큰, 총 토큰, 평균 지연 시간을 일자별 파티션 필터(`_TABLE_SUFFIX`)를 적용하여 1분 내에 산출하는 집계 SQL을 생성 및 실행한다.

### FR-03: 결정론적 가상 실행(`--dry-run`) 스모크 테스트
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 실제 BigQuery 호출 없이 내장된 가상 데이터를 기반으로 전체 분석 테이블 및 SQL을 0.5초 이내에 출력하고, 사내 프로젝트 ID를 가명(`sample-project-id`)으로 마스킹한다.

### FR-04: 표준 마크다운 리포트 자동 생성 및 덮어쓰기
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 실행 결과를 바탕으로 사내 공유 및 복습용 `report.md`를 표준 규격으로 자동 생성 및 갱신한다.

### FR-05: 사내 거버넌스 4대 필수 표준 라벨링 주입
- **연관 BR**: `BR-05`
- **구현 상세**: BigQuery 로그 데이터셋 및 클라우드 리소스 생성 시 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-usage-by-account`, `env=sample`, `created-by=customer-engineer`)을 반영한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `-p`/`--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `BQ_DATASET_ID` | BigQuery 프롬프트/응답 로그 데이터세트 ID | `--dataset` 미지정 시 참조, 기본값 `gemini_enterprise_logs` |
| `LOG_SINK_NAME` | Cloud Logging 라우터 싱크 이름 (참고 및 설정 안내용) | 선택적 오버라이드 |
| `DAYS` | 분석 대상 최근 기간 일수 | `-d`/`--days` 미지정 시 참조, 기본값 `7` |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

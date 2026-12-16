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

# 시스템 설계서 (SDD): Google Antigravity 사용자별 사용량 모니터링 및 쿼터 캡 진단기

본 문서는 Google Antigravity 사용자별 사용량 모니터링 및 쿼터 캡 진단기(`antigravity-user-quota-cap`)의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계와 환경 변수 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Developer Ingress (개발자 인그레스)"]
        DeveloperIDE["개발자 워크스테이션 (VS Code / JetBrains IDE 확장)"]
        DeveloperCLI["Antigravity CLI 및 데스크톱 도구"]
        SecOps["FinOps 관리자 / 보안 운영팀"]
    end

    subgraph Layer2["Layer 2: Security & IAM Policy Boundary (거버넌스 경계)"]
        IAMPolicy["Cloud IAM (roles/discoveryengine.agentspaceUser)"]
        CapMarkerRole["차단 마커 역할 (CustomAntigravityCapBlocked)"]
        ConditionalExpiry["익일 자정(00:00 UTC) 자동 만료 조건식 바인딩"]
    end

    subgraph Layer3["Layer 3: Diagnostic & Audit Runtime (감사 분석 런타임)"]
        InferenceLogs["Cloud Logging (businessaicode.googleapis.com/inference_response)"]
        QuotaCapCLI["diagnose.py 사용자별 토큰 집계 및 캡 분석기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & Foundation Models (대상 모델 및 백엔드)"]
        AntigravityBackend["Google Antigravity 모델 인퍼런스 엔진"]
        DiscoveryEngine["Discovery Engine 기업용 지식 인덱스"]
    end

    DeveloperIDE --> AntigravityBackend
    DeveloperCLI --> AntigravityBackend
    AntigravityBackend --> InferenceLogs
    AntigravityBackend --> DiscoveryEngine
    SecOps --> QuotaCapCLI
    QuotaCapCLI --> InferenceLogs
    QuotaCapCLI --> IAMPolicy
    QuotaCapCLI --> CapMarkerRole
    CapMarkerRole --> ConditionalExpiry
    QuotaCapCLI --> ReportOutput
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Developer as 사내 개발자 (IDE / CLI)
    actor FinOps as FinOps / 보안 관리자
    participant Backend as Antigravity 백엔드 인퍼런스
    participant Logging as Cloud Logging (businessaicode)
    participant CLI as 진단 CLI (diagnose.py)
    participant IAM as Cloud IAM 정책 관리
    participant Report as 진단 리포트 생성기 (report.md)

    Developer->>Backend: 코드 자동완성 / 프롬프트 추론 요청
    Backend->>Logging: inference_response 기록 (principalEmail, tokens)
    Backend-->>Developer: 코드 제안 및 답변 반환

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 사용자별 인퍼런스 로그 수집 및 집계
    FinOps->>CLI: python diagnose.py --dry-run
    CLI->>Logging: entries.list(filter='logName=".../businessaicode.googleapis.com%2Finference_response"')
    Logging-->>CLI: LogEntries (사용자별 프롬프트/응답 토큰 및 요청 수)
    CLI->>CLI: 일일 쿼터 캡(5,000,000 토큰) 초과 여부 평가
    end

    rect rgb(255, 245, 240)
    note right of IAM: 2단계: IAM 통제성 분류 및 조건부 만료 처방
    CLI->>IAM: getIamPolicy(projectId)
    IAM-->>CLI: PolicyBindings (user: 직접 바인딩 vs group: 상속 권한)
    CLI->>CLI: ENFORCEABLE_ALLOWED vs NOT_ENFORCEABLE 분류
    CLI->>Report: generate_markdown_report()
    Report-->>FinOps: 초과자 목록, CustomAntigravityCapBlocked 처방 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **로그 기반 비침습 사용량 추적**: 별도 프록시 서버를 앞단에 배치하지 않고 `Cloud Logging`의 `businessaicode.googleapis.com/inference_response` 인퍼런스 메타데이터 로그에서 `principalEmail`, `promptTokenCount`, `candidatesTokenCount`를 직접 집계하여 운영 오버헤드를 제거한다.
- **조건부 만료 IAM 마커 역할 기반 무인 자율 복구**: 쿼터 캡 초과자의 기본 접근 역할을 일시 해제하고 익일 자정(`00:00 UTC`) 자동 만료 조건식(`request.time < timestamp(...)`)이 결합된 `CustomAntigravityCapBlocked` 마커 역할을 처방하여 관리자 수동 복구 병목을 제거한다.
- **IAM 바인딩 통제성 사전 분류**: 개별 사용자 바인딩(`user:`)과 그룹(`group:`), 도메인(`domain:`), 상위 조직 상속 권한을 사전에 구분(`ENFORCEABLE_ALLOWED` 대 `NOT_ENFORCEABLE`)하여 프로젝트 레벨 명령어 적용 시 오작동을 방지한다.

### 보안 경계 및 복원력 설계
- **읽기 전용 최소 권한 경계**: `diagnose.py`는 `roles/logging.viewer`, `roles/serviceusage.serviceUsageViewer`, `roles/resourcemanager.viewer` 조회 권한만 사용하며 실제 IAM 정책을 직접 변경하지 않는다. 모든 차단 및 복구 명령어는 관리자의 명시적 검토 후 수동 실행하도록 처방전으로 출력한다.
- **가상 실행 및 폴백 복원력**: `--dry-run` 플래그 실행 시 외부 API 호출 없이 내장 시뮬레이션 데이터로 전체 파이프라인을 1초 이내에 검증하며, CLI 인자, `.env`, `gcloud config` 순의 계층형 폴백을 통해 비대화형 실행 환경에서도 프로세스 멈춤 없이 동작한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance: 1 NFR = 1 Atomic Concern)

- **NFR-01 (읽기 전용 최소 IAM 권한 준수)**: `roles/logging.viewer`, `roles/serviceusage.serviceUsageViewer`, `roles/resourcemanager.viewer` 조회 권한만 요구하며 프로젝트 IAM 정책을 직접 변경하지 않는다.
- **NFR-02 (순수 Python 크로스 플랫폼 실행)**: 쉘 래퍼 없이 `python diagnose.py` 단일 명령으로 Linux, macOS, Windows에서 실행되며 실시간 표준 출력을 지원한다.
- **NFR-03 (외부 호출 없는 결정론적 가상 실행)**: `--dry-run` 모드에서 외부 Cloud Logging 또는 IAM API를 호출하지 않고 내장 시뮬레이션 데이터로 1초 이내에 진단 파이프라인을 완주한다.
- **NFR-04 (민감 정보 및 실환경 프로젝트 비식별화)**: 모의 실행 출력 및 `report.md`에 실환경 프로젝트 ID와 실명 PII를 노출하지 않고 가명(`sample-project-id`)을 적용한다.

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: Cloud Scheduler, Cloud Run 잡 등 정기 배치 자동화 리소스를 생성할 때에는 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=antigravity-user-quota-cap,env=sample,created-by=customer-engineer`).
- **기본 배포 리전 정책**: 배치 자동화 인프라 리소스는 서울 리전(`asia-northeast3`)을 기본값으로 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (사용자별 토큰 및 요청 사용량 집계) | **FR-01** (사용자별 인퍼런스 로그 수집 및 메트릭 파싱) | `diagnose.py` (`fetch_inference_logs`, `parse_usage_data`) |
| **BR-02** (기간별 쿼터 캡 초과자 식별) | **FR-02** (기간별 토큰 및 요청 수 캡 임계치 평가) | `diagnose.py` (`evaluate_quota_caps`) |
| **BR-03** (IAM 바인딩 기반 통제 가능 여부 분류) | **FR-03** (IAM 바인딩 통제성 분류 및 커버리지 산출) | `diagnose.py` (`classify_iam_enforceability`) |
| **BR-04** (조건부 만료 IAM 마커 역할 차단 처방) | **FR-04** (`CustomAntigravityCapBlocked` 조건부 만료 처방 생성) | `diagnose.py` (`prescribe_iam_actions`) |
| **BR-05** (Log Analytics SQL 및 정기 배치 가이드) | **FR-05** (BigQuery Log Analytics 집계 SQL 및 배치 가이드 출력) | `diagnose.py` (`render_batch_and_sql_guide`) |
| **BR-06** (마크다운 진단 리포트 자동 생성) | **FR-06** (`report.md` 표준 마크다운 리포트 자동 덮어쓰기) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-07** (자동화 파이프라인용 JSON 출력) | **FR-07** (`--json` 구조화 JSON 표준 출력) | `diagnose.py` (`emit_json_output`) |
| **BR-08** (4대 표준 리소스 라벨링 준수) | **FR-08** (배치 리소스 처방 명령 내 4대 표준 라벨 주입) | `diagnose.py` (`STANDARD_LABELS`) |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) | 통제 기준 |
| :--- | :--- | :--- |
| **BR-01** (사용자별 토큰 및 요청 사용량 집계) | **NFR-01** | 읽기 전용 최소 IAM 권한 준수 |
| **BR-02** (기간별 쿼터 캡 초과자 식별) | **NFR-02** | 순수 Python 크로스 플랫폼 실행 |
| **BR-03** (IAM 바인딩 기반 통제 가능 여부 분류) | **NFR-01** | IAM 정책 비변경 및 조회 전용 |
| **BR-04** (조건부 만료 IAM 마커 역할 차단 처방) | **NFR-01** | 관리자 검토용 처방 출력 전용 |
| **BR-05** (Log Analytics SQL 및 정기 배치 가이드) | **NFR-02** | 쉘 래퍼 없는 단일 명령 실행 |
| **BR-06** (마크다운 진단 리포트 자동 생성) | **NFR-03**, **NFR-04** | 결정론적 가상 실행 및 `sample-project-id` 비식별화 |
| **BR-07** (자동화 파이프라인용 JSON 출력) | **NFR-02**, **NFR-03** | 크로스 플랫폼 표준 출력 및 1초 이내 완주 |
| **BR-08** (4대 표준 리소스 라벨링 준수) | **NFR-04** | 비식별화 및 4대 표준 라벨 거버넌스 |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~, 1 FR = 1 Atomic Concern)

### FR-01: 사용자별 인퍼런스 로그 수집 및 메트릭 파싱
- **연관 BR**: `BR-01`
- **구현 상세**: Cloud Logging의 `logName="projects/{PROJECT_ID}/logs/businessaicode.googleapis.com%2Finference_response"` 필터로 지정 기간(`--period`) 로그를 조회하고, `jsonPayload`에서 `principalEmail`, `promptTokenCount`, `candidatesTokenCount`, `clientInfo`를 추출해 사용자별로 합산한다.

### FR-02: 기간별 토큰 및 요청 수 캡 임계치 평가
- **연관 BR**: `BR-02`
- **구현 상세**: 집계 기간(`daily`, `weekly`, `monthly`)과 지정된 캡 임계치(기본값: 일일 5,000,000 토큰, 1,000회 요청)를 사용자별 사용량과 대조해 초과 사용자를 식별한다.

### FR-03: IAM 바인딩 통제성 분류 및 커버리지 산출
- **연관 BR**: `BR-03`
- **구현 상세**: 프로젝트 IAM 정책을 조회해 직접 `user:` 바인딩 보유 대상(`ENFORCEABLE_ALLOWED`)과 그룹(`group:`), 도메인(`domain:`), 상속 권한 보유 대상(`NOT_ENFORCEABLE`)을 구분하고 전체 사용자 대비 통제 가능 비율을 계산한다.

### FR-04: `CustomAntigravityCapBlocked` 조건부 만료 처방 생성
- **연관 BR**: `BR-04`
- **구현 상세**: `ENFORCEABLE_ALLOWED` 초과 사용자에 대해 `CustomAntigravityCapBlocked` 마커 역할 부여와 익일 자정(`00:00 UTC`) 자동 만료 조건식(`request.time < timestamp(...)`)이 결합된 `gcloud` 명령어를 생성한다.

### FR-05: BigQuery Log Analytics 집계 SQL 및 배치 가이드 출력
- **연관 BR**: `BR-05`
- **구현 상세**: 대규모 조직 전수 조회용 BigQuery Linked Dataset 표준 집계 SQL 쿼리와 Cloud Scheduler 및 Cloud Run 잡 기반 15분 주기 자동화 배치 연계 가이드를 출력한다.

### FR-06: `report.md` 표준 마크다운 리포트 자동 덮어쓰기
- **연관 BR**: `BR-06`
- **구현 상세**: 진단 실행 시 터미널 요약 표, 초과 계정 분석, IAM 처방 명령어 및 Log Analytics SQL을 포함한 `report.md` 파일을 스크립트 디렉터리 절대 경로에 자동 기록 및 갱신한다.

### FR-07: `--json` 구조화 JSON 표준 출력
- **연관 BR**: `BR-07`
- **구현 상세**: `--json` 플래그 지정 시 사용자별 토큰, 요청 수, 통제성 분류, 초과 여부 필드를 포함한 유효한 JSON 문자열을 표준 출력으로 반환한다.

### FR-08: 배치 리소스 처방 명령 내 4대 표준 라벨 주입
- **연관 BR**: `BR-08`
- **구현 상세**: 연계 Cloud Scheduler 및 Cloud Run 잡 구성 가이드에 `managed-by=google-cloud-0-to-1`, `scenario=antigravity-user-quota-cap`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 플래그를 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 GCP 프로젝트 ID | `gcloud config get-value project` 활성 프로젝트 자동 감지 (가상 실행 시 `sample-project-id`) |
| `CAP_PERIOD` | 쿼터 집계 기간 (`daily`, `weekly`, `monthly`) | 기본값 `daily` 적용 |
| `CAP_TOKENS` | 사용자당 토큰 상한 임계치 | 기본값 `5000000` 적용 |
| `CAP_REQUESTS` | 사용자당 요청 수 상한 임계치 | 기본값 `1000` 적용 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

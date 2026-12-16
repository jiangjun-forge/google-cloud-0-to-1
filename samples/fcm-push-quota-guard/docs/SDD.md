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

# 시스템 설계서 (SDD): FCM 대량 푸시 쿼터 고갈 방어 및 429 쓰로틀링 복원력 진단

본 문서는 Firebase Cloud Messaging(FCM) HTTP v1 API의 분당 다운스트림 메시지 할당량 초과로 발생하는 429 쓰로틀링과 재시도 폭풍을 진단하고 복원력 패턴을 처방하기 위한 시스템 아키텍처, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 규약을 정의한다. 비즈니스 배경은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: Client & Campaign Ingress (마케팅 및 발송 요청)"]
        MarketingCampaign["대규모 마케팅 / 긴급 공지 발송 시스템"]
        PushOperator["모바일 서비스 운영자 / 인프라 엔지니어"]
    end

    subgraph Layer2["Layer 2: Rate Limiting & Resilience Boundary (복원력 경계)"]
        TokenBucket["토큰 버킷 속도 제한기 (초당 송신 상한 억제)"]
        ExponentialJitter["Full Jitter 지수 백오프 (429 재시도 폭풍 방지)"]
        TopicFanout["FCM 토픽 기반 브로드캐스트 팬아웃"]
    end

    subgraph Layer3["Layer 3: Serving & Diagnostic Runtime (런타임 제어 평면)"]
        PushWorkers["Cloud Run / GKE 푸시 발송 워커"]
        QuotaGuardCLI["diagnose.py 다운스트림 쿼터 및 복원력 분석기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & Mobile Endpoints (대상 모바일 백엔드)"]
        FCMBackend["Firebase Cloud Messaging HTTP v1 API (fcm.googleapis.com)"]
        MobileClients["Android / iOS 단말 기기"]
        QuotaExhaustSink["[위험] 429 RESOURCE_EXHAUSTED 쓰로틀링 드롭"]
    end

    MarketingCampaign --> TokenBucket
    TokenBucket --> PushWorkers
    PushWorkers --> ExponentialJitter
    ExponentialJitter --> FCMBackend
    TopicFanout --> FCMBackend
    FCMBackend --> MobileClients
    FCMBackend -.->|"쿼터 초과 시 발생"| QuotaExhaustSink
    PushOperator --> QuotaGuardCLI
    QuotaGuardCLI --> FCMBackend
    QuotaGuardCLI --> ReportOutput
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Operator as 모바일 인프라 운영자 / 개발자
    participant Backend as 푸시 발송 백엔드 (Cloud Run / GKE)
    participant FCM as Firebase Cloud Messaging HTTP v1 API
    participant Device as 모바일 기기 단말 (iOS / Android)
    participant CLI as 진단 CLI (diagnose.py)
    participant Report as 진단 리포트 생성기 (report.md)

    Backend->>FCM: POST /v1/projects/.../messages:send (대량 발송)
    alt 분당 쿼터(600,000건) 초과 시
        FCM-->>Backend: 429 RESOURCE_EXHAUSTED (Quota Exceeded)
        Backend-->>Backend: 재시도 폭풍(Retry Storm) 발생 및 지연 누적
    else 안전 속도 제어 시
        FCM-->>Device: 푸시 알림 정상 전달
    end

    rect rgb(240, 245, 255)
    note right of CLI: 진단 단계: 다운스트림 쿼터 및 복원력 패턴 평가
    Operator->>CLI: python diagnose.py --dry-run
    CLI->>FCM: QuotaMetrics 수집 (피크 발송량 vs 분당 할당량)
    CLI->>CLI: 4대 복원력 항목(쿼터 초과, 속도 제한, Full Jitter, 토픽 팬아웃) 진단
    CLI->>Report: generate_markdown_report()
    Report-->>Operator: 종합 진단 표, 콘솔 쿼터 증설 가이드, 복원력 코드 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

- **핵심 설계 원리 (Core Design Rationale)**: 대규모 푸시 발송 시 발생하는 `429 RESOURCE_EXHAUSTED` 장애는 단순한 API 한도 부족뿐 아니라 무제한 동시 발송과 고정 지연 재시도가 결합된 재시도 폭풍(Retry Storm)에서 비롯된다. 본 도구는 프로젝트 분당 할당량 대비 피크 발송량 소진율을 정량 진단하고, 토큰 버킷 속도 제한기(Token Bucket Rate Limiter), Full Jitter 지수 백오프, 토픽 팬아웃 구조를 결합한 다층 복원력 처방을 산출한다.
- **보안 및 최소 권한 경계**: 진단 CLI는 순수 읽기 전용으로 동작하며 `roles/serviceusage.serviceUsageViewer` 및 `roles/monitoring.viewer` 권한만 요구한다. 할당량 상향 요청(`roles/serviceusage.quotaAdmin`)은 운영자가 Google Cloud Console에서 명시적으로 승인하는 분리된 절차를 따른다.
- **복원력 및 폴백 설계**: `--dry-run` 플래그 실행 시 외부 GCP API 호출을 전면 차단하고 내장 시뮬레이션 데이터(피크 750,000건/분, 할당량 600,000건/분)로 1초 이내에 리포트를 검증한다. 비대화형 CI/CD 환경(`not sys.stdin.isatty()`)에서는 입력 대기 없이 기본 후보를 자동 채택하여 프로세스 멈춤을 방지한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance: 1 NFR = 1 Atomic Concern)

- **NFR-01 (읽기 전용 최소 IAM 권한 준수)**: `roles/monitoring.viewer` 및 `roles/serviceusage.serviceUsageViewer` 조회 권한만 요구하며 프로젝트 할당량이나 리소스를 자동 변경하지 않는다.
- **NFR-02 (비대화형 환경 무정지 호환성)**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 및 실환경 프로젝트 비식별화)**: 소스 코드 및 출력 리포트에 실제 프로젝트 ID나 개인 식별 정보(PII)를 노출하지 않고 `sample-project-id` 가명을 적용한다.
- **NFR-04 (서울 리전 기본 발송 백엔드 배치)**: 연계 Cloud Run, GKE 및 모니터링 리소스의 기본 배포 리전은 대한민국 서울 리전(`asia-northeast3`)을 적용한다.

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: 연계 푸시 발송 백엔드(`Cloud Run`, `GKE`) 및 모니터링 리소스 생성 시 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=fcm-push-quota-guard`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 파라미터 확정) | **FR-01** (계층형 환경 설정 탐색 및 발송/할당량 파라미터 확정) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (FCM 다운스트림 쿼터 및 4대 복원력 진단) | **FR-02** (분당 쿼터 소진율 및 4대 복원력 패턴 등급 평가) | `diagnose.py` (`diagnose_fcm_quota`, `audit_resilience_patterns`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (`--dry-run` 외부 무호출 스모크 테스트 모드) | `diagnose.py` (`get_mock_scenario`) |
| **BR-04** (할당량 증설 가이드 및 복원력 코드 처방) | **FR-04** (할당량 콘솔 Bare URL 및 토큰 버킷/Full Jitter 코드 생성) | `diagnose.py` (`build_resilience_prescriptions`) |
| **BR-05** (마크다운 진단 리포트 자동 생성) | **FR-05** (`report.md` 표준 마크다운 리포트 자동 덮어쓰기) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-06** (자동화 파이프라인용 JSON 출력) | **FR-06** (`--json` 구조화 JSON 표준 출력) | `diagnose.py` (`emit_json_output`) |
| **BR-07** (4대 표준 리소스 라벨링 준수) | **FR-07** (발송 백엔드 및 모니터링 가이드 내 4대 표준 라벨 주입) | `diagnose.py`, `README.md`, `report.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 파라미터 확정) | **NFR-02**, **NFR-04** |
| **BR-02** (FCM 다운스트림 쿼터 및 4대 복원력 진단) | **NFR-01** |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** |
| **BR-04** (할당량 증설 가이드 및 복원력 코드 처방) | **NFR-01** |
| **BR-05** (마크다운 진단 리포트 자동 생성) | **NFR-03** |
| **BR-06** (자동화 파이프라인용 JSON 출력) | **NFR-02** |
| **BR-07** (4대 표준 리소스 라벨링 준수) | **NFR-03**, **NFR-04** |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~, 1 FR = 1 Atomic Concern)

### FR-01: 계층형 환경 설정 탐색 및 발송/할당량 파라미터 확정
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자 > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트, 피크 분당 발송량(`--peak-msg-per-min`) 및 분당 할당량(`--quota-limit-per-min`)을 확정한다.

### FR-02: 분당 쿼터 소진율 및 4대 복원력 패턴 등급 평가
- **연관 BR**: `BR-02`
- **구현 상세**: FCM HTTP v1 API 분당 다운스트림 할당량 대비 피크 발송량 소진율과 속도 제한, Full Jitter 지수 백오프, 토픽 팬아웃 4대 복원력 항목을 평가해 `PASS`, `WARNING`, `CRITICAL` 등급을 산출한다.

### FR-03: `--dry-run` 외부 무호출 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 FCM 및 Cloud Monitoring API 호출을 우회하고 내장 시뮬레이션 데이터(피크 750,000건/분, 할당량 600,000건/분)로 1초 이내에 진단을 완주한다.

### FR-04: 할당량 콘솔 Bare URL 및 토큰 버킷/Full Jitter 코드 생성
- **연관 BR**: `BR-04`
- **구현 상세**: Google Cloud 할당량 상향 콘솔 Bare URL과 토큰 버킷 속도 제한기, Full Jitter 지수 백오프 표준 코드 템플릿을 생성한다.

### FR-05: `report.md` 표준 마크다운 리포트 자동 덮어쓰기
- **연관 BR**: `BR-05`
- **구현 상세**: 4대 복원력 항목 진단 표, 할당량 소진율, 증설 권고치 및 복원력 코드를 담은 `report.md`를 스크립트 디렉터리 절대 경로에 자동 생성 및 덮어쓴다.

### FR-06: `--json` 구조화 JSON 표준 출력
- **연관 BR**: `BR-06`
- **구현 상세**: `--json` 플래그 지정 시 진단 상태, 소진율 및 4대 복원력 항목 필드를 유효한 JSON 형식으로 표준 출력한다.

### FR-07: 발송 백엔드 및 모니터링 가이드 내 4대 표준 라벨 주입
- **연관 BR**: `BR-07`
- **구현 상세**: Cloud Run/GKE 발송 백엔드 및 Cloud Monitoring 알림 정책 가이드 명령어에 `managed-by=google-cloud-0-to-1`, `scenario=fcm-push-quota-guard`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨을 누락 없이 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 GCP/Firebase 프로젝트 ID | `--project-id` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `PEAK_MESSAGES_PER_MINUTE` | 피크 시 분당 푸시 발송 시도량 | `--peak-msg-per-min` > `.env` > 기본값 `750000` |
| `CURRENT_QUOTA_LIMIT_PER_MINUTE` | 현재 프로젝트의 분당 다운스트림 할당량 | `--quota-limit-per-min` > `.env` > 기본값 `600000` |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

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

# 시스템 설계서 (SDD): Google Cloud LRO 비동기 작업 폴링 쿼터 고갈 및 429 장애 진단 도구 (lro-polling-quota-guard)

본 문서는 `lro-polling-quota-guard` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 비동기 폴링 최적화 설계 원리, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Worker Ingress (동시 비동기 작업 제출)"]
        direction TB
        ClientApp["클라이언트 앱 / 워커 프로세스<br/>(Speech, DocAI, Video, Translate)"]
        BatchTrigger["배치 요청 트리거<br/>(BatchRecognize / BatchProcess)"]
        ClientApp --> BatchTrigger
    end

    subgraph Layer2["Layer 2: Quota & Rate Limit Boundary (할당량 경계)"]
        direction TB
        MainJobQuota["작업 제출 쿼터 (여유)<br/>(batch_recognize_requests: 300 RPM)"]
        PollQuota["폴링 작업 쿼터 (병목 지점)<br/>(operation_requests: 150 RPM)"]
    end

    subgraph Layer3["Layer 3: Diagnostic & Resilience Engine (진단 및 복원력 엔진)"]
        direction TB
        GuardEngine["lro-polling-quota-guard<br/>(diagnose.py)"]
        CustomPoller["커스텀 지수 백오프 폴러<br/>(initial=15s, max=30s, multiplier=1.5)"]
        TasksQueue["비동기 분리 큐<br/>(Cloud Tasks / Pub/Sub)"]
    end

    subgraph Layer4["Layer 4: Target Backend & GCP LRO (백엔드 서비스)"]
        direction TB
        SpeechService["Cloud Speech-to-Text V2"]
        DocAIService["Document AI"]
        VideoService["Cloud Video Intelligence"]
        TranslateService["Cloud Translation V3"]
    end

    BatchTrigger --> MainJobQuota
    MainJobQuota --> SpeechService
    MainJobQuota --> DocAIService
    MainJobQuota --> VideoService
    MainJobQuota --> TranslateService

    ClientApp -.->|"기본 폴링 (초당 반복)"| PollQuota
    PollQuota -.->|"150 RPM 초과 시 429 에러"| GuardEngine
    GuardEngine ==>|"처방 1: 폴링 주기 최적화 (-85%)"| CustomPoller
    GuardEngine ==>|"처방 2: 비동기 큐 분리 아키텍처"| TasksQueue
    CustomPoller --> SpeechService
    TasksQueue --> SpeechService
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Engineer as 클라우드 엔지니어 / 개발자
    participant CLI as CLI 컨트롤러 (diagnose.py)
    participant SimEngine as 트래픽 시뮬레이션 엔진
    participant MatrixGen as 쿼터 매트릭스 생성기
    participant Prescription as RCA 및 처방 합성기
    participant FileSys as 로컬 파일 시스템 (report.md)

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 동시성 기반 LRO 폴링 트래픽 모델링
    Engineer->>CLI: python diagnose.py --service speech-to-text --concurrency 12
    CLI->>SimEngine: simulate_lro_polling_load(service, concurrency)
    SimEngine->>SimEngine: 기본 SDK 폴링 호출량 계산 (17 RPM/worker)
    SimEngine->>SimEngine: 최적화 커스텀 폴링 호출량 계산 (2.5 RPM/worker)
    SimEngine->>SimEngine: 할당량 소진율 산출 및 위험도 판정 (SAFE/WARNING/CRITICAL)
    SimEngine-->>CLI: 시뮬레이션 결과 데이터세트 반환
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: RCA 브리핑 및 마크다운 리포트 생성
    CLI->>MatrixGen: render_assessment_table(res)
    MatrixGen-->>CLI: 콘솔 지표 vs 실제 병목 지표 대조표 출력
    CLI->>Prescription: render_rca_and_prescription(res)
    Prescription-->>CLI: SDK 커스텀 Polling 코드 및 비동기 큐 전환 가이드 출력
    CLI->>FileSys: save_markdown_report(report.md)
    FileSys-->>CLI: 파일 덮어쓰기 완료
    CLI-->>Engineer: 터미널 결과 브리핑 및 report.md 생성 완료 안내
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- **숨겨진 폴링 병목(`operation_requests`) 분리 모델링**: Speech-to-Text V2, Document AI, Video Intelligence, Translation V3 등 비동기 장기 실행 작업(LRO)에서 `operation.result()` 기본 폴링 루프가 초당 반복 `GetOperation` 요청을 유발해 주 작업 요청 쿼터와 별개인 `operation_requests` 한도(기본 120~150 RPM)를 소진시키는 착시 장애를 정량 모델링한다.
- **2단계 복원력 처방 패턴**:
  1. **즉시 조치 (`google.api_core.polling` 커스텀 지수 백오프)**: `initial=15.0`, `maximum=30.0`, `multiplier=1.5` 설정으로 폴링 호출량을 85% 이상 절감한다.
  2. **구조적 분리 (Cloud Tasks / Pub/Sub 비동기 큐)**: `operation.operation.name`만 큐에 적재하고 백그라운드 워커가 `GetOperationRequest` 단발성 조회를 수행해 스레드 블로킹을 제거한다.
- **최소 읽기 전용 경계 및 복원력**: `roles/monitoring.viewer`와 `roles/serviceusage.serviceUsageViewer` 최소 조회 권한만 요구하며, `--dry-run` 모드에서 외부 API 호출 없이 즉시 시뮬레이션 결과를 도출한다.

### 권장 복원력 구현 패턴
```python
from google.api_core import polling

# 초기 대기 15초, 최대 주기 30초, 배수 1.5 지수 백오프
custom_polling = polling.DEFAULT_POLLING.with_delay(
    initial=15.0,
    maximum=30.0,
    multiplier=1.5,
)
result = operation.result(polling=custom_polling, timeout=3600)
```

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

### 비기능적 기술 요구 사항 (NFR)

- **NFR-01 (크로스 플랫폼 순수 Python 직접 실행)**: 쉘 래퍼 종속성 없이 `python diagnose.py` 단일 명령어로 Linux, macOS, Windows에서 직접 실행된다.
- **NFR-02 (가상 실행 모드 (`--dry-run`))**: 실제 클라우드 API 호출이나 권한 요구 없이 모의 계산 데이터를 통해 결과를 즉시 검증할 수 있어야 한다.
- **NFR-03 (자동 탐지 우선 (Auto-Discovery First))**: CLI 인자가 생략되었을 때 `gcloud` 활성 프로젝트 및 리전 설정을 계층적으로 탐색하여 자동 설정한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다.

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: 비동기 LRO 파이프라인 연계 리소스(Cloud Storage 버킷, Cloud Tasks 큐, Pub/Sub 토픽 등) 생성 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=lro-polling-quota-guard`
  - `env=sample`
  - `created-by=customer-engineer`
- **민감 정보 비식별화 및 리전 정책**: 실제 프로젝트 ID 및 PII를 하드코딩하지 않으며(`sample-project-id` 가명 사용), 일반 GCP 연계 인프라는 `asia-northeast3`를 기본 리전으로 권장한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (다중 LRO 서비스 백그라운드 폴링 모델링) | **FR-01** (동시성 기반 LRO 폴링 트래픽 모델링) | `diagnose.py` (`simulate_lro_polling_load`) |
| **BR-02** (대시보드 지표 착시 규명 및 RCA) | **FR-02** (진단 리포트 및 RCA 출력) | `diagnose.py` (`render_assessment_table`, `render_rca_and_prescription`) |
| **BR-03** (클라이언트 SDK 즉각 조치 처방) | **FR-03** (SDK 커스텀 Polling 코드 스니펫 자동 생성) | `diagnose.py` (`render_rca_and_prescription`) |
| **BR-04** (엔터프라이즈 비동기 큐 분리 가이드 및 리포트 생성) | **FR-04** (비동기 큐 분리 가이드 및 마크다운 리포트 자동 생성) | `diagnose.py` (`build_markdown_report`, `save_markdown_report`) |
| **BR-05** (사내 거버넌스 4대 필수 라벨링) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (다중 LRO 서비스 백그라운드 폴링 모델링) | **NFR-02** (가상 실행 모드) |
| **BR-02** (대시보드 지표 착시 규명 및 RCA) | **NFR-01** (크로스 플랫폼 실행) |
| **BR-03** (클라이언트 SDK 즉각 조치 처방) | **NFR-01** (크로스 플랫폼 실행) |
| **BR-04** (엔터프라이즈 비동기 큐 분리 가이드 및 리포트 생성) | **NFR-04** (리포트 절대 경로 저장) |
| **BR-05** (사내 거버넌스 4대 필수 라벨링) | **NFR-03** (자동 탐지 우선) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 동시성 기반 LRO 폴링 트래픽 모델링
- **연관 BR**: `BR-01`
- **구현 상세**: 동시 작업 수 $N$에 대해 기본 SDK 폴링 호출량 $R_{default} = N \times 17 \text{ RPM}$ 및 최적화 폴링 호출량 $R_{opt} = N \times 2.5 \text{ RPM}$을 계산하고, 서비스별 할당량 대비 소진율에 따라 `CRITICAL_RISK`(100% 이상), `WARNING_RISK`(70% 이상), `SAFE`로 판정한다.

### FR-02: 진단 리포트 및 RCA 출력
- **연관 BR**: `BR-02`
- **구현 상세**: 주 작업 요청 쿼터 토큰과 `operation_requests` 쿼터 토큰을 구분한 매트릭스 표 및 429 오류 근본 원인 분석(RCA) 텍스트를 출력한다.

### FR-03: SDK 커스텀 Polling 코드 스니펫 자동 생성
- **연관 BR**: `BR-03`
- **구현 상세**: `google.api_core.polling.DEFAULT_POLLING.with_delay(initial=15.0, maximum=30.0, multiplier=1.5)` 적용 코드 스니펫을 서비스별로 즉시 출력한다.

### FR-04: 비동기 큐 분리 가이드 및 마크다운 진단 리포트 (`report.md`) 자동 생성
- **연관 BR**: `BR-04`
- **구현 상세**: Cloud Tasks/Pub/Sub 기반 `GetOperationRequest` 비동기 큐 분리 아키텍처 가이드와 평가 지표를 담은 `report.md` 파일을 스크립트 디렉터리 절대 경로에 자동 기록 및 갱신한다.

### FR-05: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-05`
- **구현 상세**: 비동기 LRO 파이프라인 연계 리소스 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=lro-polling-quota-guard`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `SERVICE_TYPE` | 점검 대상 비동기 LRO 서비스 유형 | `speech-to-text` |
| `LOCATION` | API 리전 위치 | `gcloud config get-value compute/region` 또는 `us-central1` |
| `CONCURRENCY` | 동시 실행 비동기 배치 작업 수 | `12` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값`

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

# 시스템 설계서 (SDD): Cloud Run Compute CUD 약정 할인 최적화 및 권장 엔진 과소 약정 분석

본 문서는 `cloud-run-cud-optimizer`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 및 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 테스트 전략, 테스트 케이스(`FR/NFR -> TC`) 및 세부 CLI 호출 옵션은 [TDD](TDD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Traffic Ingress (트래픽 계층)"]
        ExternalUsers["외부 클라이언트 및 사용자 트래픽"]
        FinOps["FinOps 엔지니어 / 인프라 관리자"]
    end

    subgraph Layer2["Layer 2: Security & Resource Policy (거버넌스 경계)"]
        IAMPolicy["Cloud IAM (roles/run.viewer, roles/billing.viewer)"]
        OrgPolicy["조직 정책 및 4대 필수 라벨링 거버넌스"]
        CUDBoundary["Compute Flexible CUD 약정 풀"]
    end

    subgraph Layer3["Layer 3: Serving & Diagnostic Runtime (런타임 분석)"]
        CloudRunServices["Cloud Run 서버리스 인스턴스 (Scale-in / Scale-out)"]
        DiagnosticCLI["diagnose.py 시계열 바닥선(Trough) 분석기"]
        ReportOutput["최적 약정액 권고 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Billing & Observability (결제 및 관측 지표)"]
        CloudBilling["Cloud Billing 약정 할인 엔진"]
        CloudMonitoring["Cloud Monitoring (컨테이너 CPU/메모리 할당 지표)"]
        BillingExport["BigQuery 상세 결제 데이터 내보내기"]
    end

    ExternalUsers --> CloudRunServices
    CloudRunServices --> CloudMonitoring
    CloudMonitoring --> DiagnosticCLI
    FinOps --> DiagnosticCLI
    DiagnosticCLI --> IAMPolicy
    DiagnosticCLI --> CUDBoundary
    DiagnosticCLI --> ReportOutput
    CUDBoundary --> CloudBilling
    CloudBilling --> BillingExport
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor FinOps as FinOps / 인프라 엔지니어
    participant CLI as 진단 CLI (diagnose.py)
    participant RunAPI as Cloud Run API (서비스 구성 확인)
    participant Monitoring as Cloud Monitoring (시계열 메트릭)
    participant Billing as Cloud Billing (CUD 약정 분석 엔진)
    participant Report as 진단 리포트 생성기 (report.md)

    FinOps->>CLI: python diagnose.py --dry-run

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 사전 최적화 상태 점검 (CPU/min-instances)
    CLI->>RunAPI: services.list(projectId="sample-project-id")
    RunAPI-->>CLI: ServiceConfigurations (CPU 할당 정책, 동시성, min-instances)
    CLI->>CLI: 사전 최적화 여부 판정 (상시 CPU 및 유휴 인스턴스 낭비 검출)
    end

    rect rgb(245, 240, 255)
    note right of Monitoring: 2단계: 90일 시계열 지출 및 바닥선(Trough) 분석
    CLI->>Monitoring: timeSeries.list(metric="run.googleapis.com/container/cpu/allocation_time")
    Monitoring-->>CLI: TimeSeriesData (시간당 지출 및 컨테이너 가동 추이)
    CLI->>CLI: 최저 바닥선(Trough) 및 안전 마진(85%) 기반 실질 약정액 계산
    end

    rect rgb(255, 245, 240)
    note right of Report: 3단계: 콘솔 추천액 비교 및 CUD 구매 가이드 생성
    CLI->>Billing: commitments.calculate(flexibleCUD, hourlyAmount)
    Billing-->>CLI: ExpectedDiscounts (1년/3년 약정 시 월간 순 절감액)
    CLI->>Report: generate_markdown_report(AnalysisResults)
    Report-->>FinOps: CUD 비교 분석 표, 권장 약정액 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **사전 인프라 최적화 선행 원칙**: CPU 상시 할당(Always allocated), 유휴 `min-instances`, 낮은 동시성(`concurrency`) 설정을 먼저 교정한 뒤 정밀 베이스라인을 산출하여 불필요한 고정비의 장기 약정을 방지한다.
- **최저 바닥선(Trough) 기반 안전 마진 산정**: 자동 스케일링 변동성으로 인해 보수적인 콘솔 기본 추천액이 초래하는 과소 약정(Under-commitment) 트랩을 극복하되, 90일 시계열 최저 바닥선(Trough)에 안전 마진 계수(기본 `0.85`)를 곱해 과다 약정 위험을 통제한다.
- **Compute Flexible CUD 채택**: Cloud Run, GKE, Compute Engine에 공통 적용되는 Flexible CUD 기준으로 1년/3년 약정 절감 시나리오를 산출한다.
- **공식 참조 문서**:
  - 약정 사용 할인(CUD) 개요 및 플렉시블 약정 ( https://cloud.google.com/docs/cuds )
  - Cloud Run 비용 최적화 권장 사항 ( https://docs.cloud.google.com/run/docs/tips/services-cost-optimization )

### 보안 경계 및 복원력 설계
- **읽기 전용 FinOps 감사 경계**: `roles/billing.viewer`, `roles/run.viewer`, `roles/monitoring.viewer` 조회 권한만 사용하며 실제 CUD 구매나 Cloud Run 구성을 자동 변경하지 않는다. 구매 후 취소가 불가한 CUD 약정 특성상 최종 구매는 관리자가 결제 콘솔에서 직접 승인한다.
- **가상 실행 및 비대화형 복원력**: `--dry-run` 모드에서는 외부 API 호출 없이 내장 시계열 시뮬레이션 데이터로 1초 내 분석 리포트를 검증하며, `sys.stdin.isatty()` 검증으로 파이프라인 자동 실행 시 입력 대기를 방지한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 구분 | 상세 기준 |
| :---: | :--- | :--- |
| **NFR-01** | 최소 IAM 권한 준수 | 진단에 필요한 최소 읽기 권한(`roles/billing.viewer`, `roles/monitoring.viewer`, `roles/run.viewer`)만 요구하며 쓰기 권한을 강제하지 않는다. |
| **NFR-02** | 비대화형 환경 호환성 | `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기 없이 안전하게 기본 후보를 채택한다. |
| **NFR-03** | 민감 정보 비식별화 | 소스 코드 및 문서에 실제 결제 계정 ID나 프로젝트 ID를 하드코딩하지 않으며 가명(`sample-project-id`, `012345-6789AB-CDEF01`)과 Bare URL 표준을 준수한다. |
| **NFR-04** | 자원 거버넌스 및 라벨링 규약 | Cloud Run 및 연관 리소스 생성 시 4대 표준 라벨을 누락 없이 적용하여 비용 배분 및 추적성을 보장한다. |

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: Cloud Run 서비스 배포 및 최적화 작업 시 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=cloud-run-cud-optimizer,env=sample,created-by=customer-engineer`).
- **기본 배포 리전 정책**: Cloud Run 서비스 점검 및 배포 기본 리전은 서울 리전(`asia-northeast3`)을 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 (`FR-*`) | SDD 비기능 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (현장 장애 및 리스크 사전 탐지) | **FR-02** (Cloud Run 사용량 및 사전 최적화 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) | `diagnose.py` (`analyze_cloud_run_usage`, `check_pre_optimization`) |
| **BR-02** (표준화된 자동 진단 체계 구축) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **NFR-02** (비대화형 환경 호환성) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | **NFR-03** (민감 정보 비식별화) | `diagnose.py` (`get_mock_metrics`, `--dry-run`) |
| **BR-04** (실무자 조치 가이드 및 리포트 안내) | **FR-04** (콘솔 조치 가이드 및 CUD 구매 절차 안내) | **NFR-03** (보안 규약 준수) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (자원 거버넌스 라벨링 표준 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | **NFR-04** (자원 거버넌스 준수) | `README.md`, `diagnose.py` |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-02** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자 > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트, 결제 계정 및 분석 파라미터를 확정한다. |
| **FR-02** | **BR-01** | **핵심 운영 지표 및 설정 상태 정밀 진단** | Cloud Run 서비스 구성(CPU 상시 할당, `min-instances`, 동시성) 사전 최적화 상태를 점검하고, 90일 시계열 최저 바닥선(Trough) 기반 최적 Compute Flexible CUD 약정액을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04** | **직관적 콘솔 조치 가이드 및 리소스 정리 안내** | 콘솔 추천액과 실질 최적 약정액 비교 표, 1년/3년 순 절감액, 결제 콘솔 Bare URL을 `report.md`에 출력한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 라벨링 적용** | 연관 Cloud Run 리소스 배포 가이드에 4대 표준 라벨을 누락 없이 주입한다. |

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `BILLING_ACCOUNT_ID` | Cloud Billing 계정 ID | 기본 가명 `012345-6789AB-CDEF01` 또는 연결된 결제 계정 감지 |
| `LOOKBACK_DAYS` | 시계열 사용량 분석 기간(일) | 기본값 `90` 적용 |
| `SAFETY_MARGIN` | 최저 바닥선 안전 마진 계수 | 기본값 `0.85` 적용 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다. 기본 실행 모드 외의 세부 CLI 호출 옵션은 [TDD](TDD.md)를 참고한다.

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

# 시스템 설계서 (SDD): 서울 워크로드 대체 Compute Engine GPU 및 인프라 리전 레이턴시/가용성 프로브

본 문서는 서울 리전(`asia-northeast3`) GPU 및 고성능 인스턴스 재고 부족 시 100ms 미만 왕복 지연 시간(RTT)을 충족하는 인접 APAC 대안 리전(도쿄, 오사카, 대만, 싱가포르)의 네트워크 지연과 GPU 가용성을 계측하는 시스템 아키텍처, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 규약을 정의한다. 비즈니스 배경은 [BRD](BRD.md)에서, 테스트 전략, 테스트 케이스(`FR/NFR -> TC`) 및 세부 CLI 호출 옵션은 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Traffic Ingress (호출 계층)"]
        SeoulUsers["국내 사용자 트래픽 (서울 기준 인그레스)"]
        InfraOps["인프라 아키텍트 / AI 엔지니어"]
    end

    subgraph Layer2["Layer 2: Network & SLA Boundary (네트워크 경계)"]
        LatencySLA["SLA 목표: 100ms 미만 RTT 제약"]
        GoogleBackbone["Google Premium 글로벌 백본 네트워크"]
        FastHandshake["병렬 TCP 3-Way Handshake 프로빙"]
    end

    subgraph Layer3["Layer 3: Diagnostic & Profiling Runtime (진단 분석 런타임)"]
        ProbeEngine["diagnose.py RTT 계측 및 GPU 매핑 엔진"]
        RankingMatrix["4단계 적합도 랭킹 매트릭스"]
        ReportOutput["최적 대안 리전 권고 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & APAC Datacenters (대체 데이터센터)"]
        Tokyo["1순위: asia-northeast1 도쿄 (~34ms, A100/H100/L4/G4)"]
        Osaka["2순위: asia-northeast2 오사카 (~38ms, A100/L4)"]
        Taiwan["3순위: asia-east1 대만 (~46ms, A100/H100/L4/G4)"]
        Singapore["4순위: asia-southeast1 싱가포르 (~76ms, APAC 허브)"]
        Iowa["비교군: us-central1 미국 (~148ms, SLA 초과 배제)"]
    end

    SeoulUsers --> GoogleBackbone
    InfraOps --> ProbeEngine
    ProbeEngine --> FastHandshake
    FastHandshake --> GoogleBackbone
    GoogleBackbone --> Tokyo
    GoogleBackbone --> Osaka
    GoogleBackbone --> Taiwan
    GoogleBackbone --> Singapore
    GoogleBackbone --> Iowa
    FastHandshake --> LatencySLA
    LatencySLA --> RankingMatrix
    RankingMatrix --> ReportOutput
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Architect as 인프라 아키텍트 / AI 엔지니어
    participant CLI as 진단 CLI (diagnose.py)
    participant Probe as 병렬 TCP RTT 프로브 엔진
    participant APAC as APAC 리전 엔드포인트 (도쿄/오사카/대만/싱가포르)
    participant Catalog as GPU 가용성 프로필 (REGIONS_CATALOG)
    participant Report as 진단 리포트 생성기 (report.md)

    Architect->>CLI: python diagnose.py --dry-run

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: APAC 리전 프로필 로드 및 프로브 준비
    CLI->>Catalog: load_region_profiles(threshold_ms=100.0, target_gpu="all")
    Catalog-->>CLI: RegionProfiles (엔드포인트 IP/도메인, 지원 GPU 목록)
    end

    rect rgb(245, 240, 255)
    note right of Probe: 2단계: 병렬 TCP 3-Way Handshake RTT 계측
    CLI->>Probe: probe_all_regions_parallel(RegionProfiles)
    par 도쿄 리전 프로빙
        Probe->>APAC: TCP Handshake (asia-northeast1)
        APAC-->>Probe: SYN-ACK (~34ms)
    and 오사카 리전 프로빙
        Probe->>APAC: TCP Handshake (asia-northeast2)
        APAC-->>Probe: SYN-ACK (~38ms)
    and 대만 리전 프로빙
        Probe->>APAC: TCP Handshake (asia-east1)
        APAC-->>Probe: SYN-ACK (~46ms)
    and 싱가포르 리전 프로빙
        Probe->>APAC: TCP Handshake (asia-southeast1)
        APAC-->>Probe: SYN-ACK (~76ms)
    end
    Probe-->>CLI: LatencyMetrics (리전별 평균 RTT)
    end

    rect rgb(255, 245, 240)
    note right of Report: 3단계: SLA 검증, 적합도 순위화 및 리포트 작성
    CLI->>Report: generate_markdown_report(LatencyMetrics)
    Report->>Report: 100ms SLA 대조 및 최적 적합군 순위 산출
    Report-->>Architect: 리전 레이턴시 매트릭스 표 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

- **핵심 설계 원리 (Core Design Rationale)**: 서울 리전(`asia-northeast3`)에서 고성능 GPU(H100, A100, L4, G4) 재고가 부족할 때 미국 리전(`us-central1`, ~148ms)으로 우회하면 대화형 추론 SLA(100ms 미만)를 위반하게 된다. 본 도구는 인접 APAC 4대 거점 리전(도쿄 ~30-40ms, 오사카 ~35-45ms, 대만 ~40-55ms, 싱가포르 ~70-90ms)에 대해 병렬 TCP 3-Way Handshake RTT를 계측하고 GPU 가용성 카탈로그와 교차 매핑하여 최적 대체 리전을 순위화한다.
- **보안 및 최소 권한 경계**: 로컬 TCP 소켓 레이턴시 측정 자체에는 GCP IAM 권한이 필요하지 않으며, 프로젝트 리전 쿼터 조회 시에도 읽기 전용 `roles/compute.viewer`만 요구한다.
- **복원력 및 폴백 설계**: `--dry-run` 모드에서 외부 네트워크 프로브를 우회하고 사전 벤치마크 시뮬레이션 데이터로 1초 이내에 결과를 산출한다. 소켓 연결 시 타임아웃을 강제하고 비대화형 환경(`not sys.stdin.isatty()`)에서도 입력 대기 없이 종료한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **최소 IAM 권한 준수** | 소켓 프로빙은 무권한으로 동작하며, Compute Engine 조회 시 최소 권한(`roles/compute.viewer`)만을 요구하고 불필요한 쓰기 권한을 강제하지 않는다. |
| **NFR-02** | **비대화형 환경 호환성 (CI/CD Ready)** | `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기 없이 안전하게 기본 후보를 채택한다. |
| **NFR-03** | **민감 정보 비식별화 및 보안 규약** | 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며(`sample-project-id` 가명 사용), 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다. |
| **NFR-04** | **표준 리소스 라벨링 및 기본 리전 규약** | 대체 리전에 Compute Engine 인스턴스 배포 시 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gce-region-latency-probe`, `env=sample`, `created-by=customer-engineer`)을 누락 없이 포함하며, 기준 워크로드 기본 리전으로 `asia-northeast3`를 적용한다. |

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 (`FR-*`) | SDD 비기능 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (현장 장애 및 리스크 사전 탐지) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) | `diagnose.py` (`measure_latency`, `REGIONS_DATA`) |
| **BR-02** (표준화된 자동 진단 체계 구축) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **NFR-02** (비대화형 환경 호환성) | `diagnose.py` (`parse_args`, `get_default_project`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | **NFR-03** (민감 정보 비식별화) | `diagnose.py` (`get_mock_scenario`, `--dry-run`) |
| **BR-04**, **BR-05** (조치 가이드 및 라벨링) | **FR-04** (콘솔 조치 가이드 및 4대 표준 라벨링 적용) | **NFR-03**, **NFR-04** | `diagnose.py` (`generate_markdown_report`), `report.md` |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-02** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자 > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트 및 측정 파라미터를 자동 확정한다. |
| **FR-02** | **BR-01** | **핵심 운영 지표 및 설정 상태 정밀 진단** | APAC 인접 리전(도쿄, 오사카, 대만, 싱가포르) 및 비교군(`us-central1`)에 대해 병렬 TCP RTT를 측정하고 목표 GPU 지원 여부 및 임계치 충족 등급을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 네트워크 프로브를 우회하고 내장된 표준 벤치마크 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04, BR-05** | **직관적 콘솔 조치 가이드 및 리소스 정리 안내** | 진단 결과 하단에 최적 대체 리전 배포 명령어, 4대 표준 라벨 플래그 및 리소스 삭제(Teardown) 명령어를 출력한다. |

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 GCP 프로젝트 ID | `-p`/`--project` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `MAX_LATENCY_THRESHOLD_MS` | 허용 최대 RTT 지연 임계치(ms) | `--threshold-ms` > `.env` > 기본값 `100.0` |
| `TARGET_GPU_TYPE` | 필터링할 GPU 모델명 (`H100`, `A100`, `L4`, `G4`) | `--gpu-type` > `.env` > 기본값 전체(`None`) |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다. 기본 실행 모드 외의 세부 CLI 호출 옵션은 [TDD](TDD.md)를 참고한다.

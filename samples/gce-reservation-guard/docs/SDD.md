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

# 시스템 설계서 (SDD): Compute Engine 하드웨어 예약 및 CUD 용량 보장 통합 진단기

본 문서는 Compute Engine 리전 용량 고갈(`ZONE_RESOURCE_POOL_EXHAUSTED`) 감사 로그를 역추적하고, CUD 약정 대비 물리적 Reservation 확보율과 Future Reservation(FR) 미제출(`DRAFTING`) 상태를 교차 진단하는 시스템 아키텍처, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 규약을 정의한다. 비즈니스 배경은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Workload Ingress (호출 계층)"]
        ProductionWorkload["엔터프라이즈 운영 워크로드 / AI 모델 서빙"]
        CapacityPlanner["인프라 아키텍트 / FinOps 관리자"]
    end

    subgraph Layer2["Layer 2: Capacity & CUD Policy Boundary (용량 정책 경계)"]
        OnDemandRes["물리적 온디맨드 Reservation (지정 존 하드웨어 선점)"]
        FutureRes["Future Reservation (FR 사전 심사 및 확정 용량)"]
        CUDBoundary["CUD(지속 사용 약정) 요금 할인 풀"]
    end

    subgraph Layer3["Layer 3: Diagnostic & Audit Runtime (감사 분석 런타임)"]
        AuditLogs["Cloud Audit Logs (ZONE_RESOURCE_POOL_EXHAUSTED 역추적)"]
        GuardCLI["diagnose.py CUD 대조 및 FR 상태 분석기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & Hardware Zones (물리 인프라 슬롯)"]
        PhysicalHosts["Compute Engine 물리 호스트 슬롯"]
        GPURacks["NVIDIA H100 / A100 / L4 가속기 전용 랙"]
        TargetZones["서울/도쿄 리전 타깃 존 인프라"]
    end

    ProductionWorkload --> OnDemandRes
    OnDemandRes --> PhysicalHosts
    FutureRes --> GPURacks
    CapacityPlanner --> GuardCLI
    GuardCLI --> AuditLogs
    GuardCLI --> CUDBoundary
    GuardCLI --> OnDemandRes
    GuardCLI --> FutureRes
    GuardCLI --> ReportOutput
    PhysicalHosts --> TargetZones
    GPURacks --> TargetZones
    CUDBoundary -.->|"물리 예약 없을 시 스톡아웃 위험"| PhysicalHosts
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Admin as 인프라 / FinOps 관리자
    participant CLI as 진단 CLI (diagnose.py)
    participant Logging as Cloud Logging (감사 로그)
    participant CUD as Compute Engine (CUD 약정)
    participant Res as Compute Engine (온디맨드 예약)
    participant FR as Compute Engine (Future Reservation)
    participant Report as 진단 리포트 생성기 (report.md)

    Admin->>CLI: python diagnose.py --dry-run

    rect rgb(240, 245, 255)
    note right of Logging: 1단계: ZONE_RESOURCE_POOL_EXHAUSTED 역추적
    CLI->>Logging: entries.list(filter='protoPayload.status.message:"ZONE_RESOURCE_POOL_EXHAUSTED"')
    Logging-->>CLI: StockoutEvents (발생 존, 머신 타입, 타임스탬프)
    end

    rect rgb(245, 240, 255)
    note right of CUD: 2단계: CUD 약정 vs 온디맨드 예약 대조
    CLI->>CUD: commitments.list(region="asia-northeast3")
    CUD-->>CLI: CUDList (약정 vCPU 총량)
    CLI->>Res: reservations.list(zone="asia-northeast3-a")
    Res-->>CLI: ReservationList (선점된 물리적 vCPU 총량)
    CLI->>CLI: 커버리지 산출 및 무방비 약정(Unreserved CUD) 판정
    end

    rect rgb(255, 245, 240)
    note right of FR: 3단계: Future Reservation 미제출 검출 및 처방
    CLI->>FR: futureReservations.list(zone="asia-northeast3-a")
    FR-->>CLI: FRList (상태: DRAFTING, SUBMITTED, APPROVED)
    CLI->>Report: generate_markdown_report()
    Report-->>Admin: 종합 진단 표, submit CLI 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

- **핵심 설계 원리 (Core Design Rationale)**: CUD 약정은 요금 할인만 제공할 뿐 물리적 하드웨어 슬롯을 보장하지 않으므로, 온디맨드 Reservation 또는 Future Reservation(FR)이 결합되지 않으면 피크 시 `ZONE_RESOURCE_POOL_EXHAUSTED` 장애가 발생한다. 본 도구는 Cloud Audit Logs의 스톡아웃 이력, CUD 약정 vCPU, 온디맨드 예약 vCPU 및 FR 제출 상태(`DRAFTING` vs `SUBMITTED`)를 3중 교차 대조하여 무방비 약정과 미제출 FR을 즉시 식별한다.
- **보안 및 최소 권한 경계**: 진단 CLI는 순수 읽기 전용으로 동작하며 `roles/compute.viewer` 및 `roles/logging.viewer` 권한만 요구한다. 온디맨드 예약 생성 및 FR 제출 명령어는 운영자 검토 후 수동 집행하는 변경 분리 경계를 유지한다.
- **복원력 및 폴백 설계**: `--dry-run` 모드에서 외부 GCP API 호출 없이 내장 시뮬레이션 데이터로 1초 이내에 리포트를 검증하며, 비대화형 환경(`not sys.stdin.isatty()`)에서도 입력 대기 없이 기본 리전(`asia-northeast3`)과 머신 패밀리(`n4,n2,g2,a2`)를 자동 적용한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 읽기 전용 진단 스크립트로서 `roles/compute.viewer` 및 `roles/logging.viewer` 권한만 요구하며, 클라우드 예약 생성이나 변경 작업을 자동 실행하지 않는다.
- **NFR-02 (순수 Python 단일 실행 및 가상 모드 지원)**: 외부 의존성 없이 `python diagnose.py --dry-run` 가상 실행 모드로 1초 이내에 스모크 테스트를 완결한다.
- **NFR-03 (비대화형 파이프 입력 방어)**: `not sys.stdin.isatty()` 비대화형 및 CI/CD 환경에서 입력 대기(Hang) 없이 기본 리전과 머신 패밀리를 자동 채택하여 종료한다.
- **NFR-04 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 기본 리포트 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않고 `sample-project-id` 가명만 사용하며, 모든 외부 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-05 (기본 리전 규약 준수)**: 리전 미지정 시 대한민국 서울 리전(`asia-northeast3`)을 Compute Engine 인프라 진단 및 처방 기본 리전으로 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (스톡아웃 감사 로그 역추적) | **FR-01** (스톡아웃 감사 로그 조회) | `diagnose.py` (`query_stockout_audit_logs`) |
| **BR-02** (CUD 대비 Reservation 확보율 진단) | **FR-02** (CUD 및 온디맨드 Reservation 대조) | `diagnose.py` (`check_cud_reservation_coverage`) |
| **BR-03** (Future Reservation `DRAFTING` 검출) | **FR-03** (FR 상태 파싱 및 미제출 식별) | `diagnose.py` (`audit_future_reservations`) |
| **BR-04** (예약 생성 및 FR 제출 처방 제시) | **FR-04** (온디맨드 예약 및 `submit` CLI 생성) | `diagnose.py` (`build_remediation_commands`) |
| **BR-05** (마크다운 리포트 자동 생성) | **FR-05** (`report.md` 렌더링 및 저장) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-06** (JSON 구조화 출력) | **FR-06** (`--json` 표준 출력 직렬화) | `diagnose.py` (`main`) |
| **BR-07** (4대 표준 리소스 라벨링 준수) | **FR-07** (처방 CLI 4대 표준 라벨 주입) | `diagnose.py` (`build_remediation_commands`) |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (스톡아웃 감사 로그 역추적) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-02** (CUD 대비 Reservation 확보율 진단) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (Future Reservation `DRAFTING` 검출) | **NFR-02** (가상 모드 지원) |
| **BR-04** (예약 생성 및 FR 제출 처방 제시) | **NFR-05** (기본 리전 규약 준수) |
| **BR-05** (마크다운 리포트 자동 생성) | **NFR-04** (민감 정보 비식별화) |
| **BR-06** (JSON 구조화 출력) | **NFR-03** (비대화형 파이프 입력 방어) |
| **BR-07** (4대 표준 리소스 라벨링 준수) | **NFR-05** (기본 리전 규약 준수) |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

### FR-01: 스톡아웃 감사 로그 조회
- **연관 BR**: `BR-01`
- **구현 상세**: `jsonPayload.event_subtype="compute.instances.insert"` 및 `protoPayload.status.message:"ZONE_RESOURCE_POOL_EXHAUSTED"` 필터를 사용하여 지정 기간(`-d`/`--days`, 기본 14일) 동안 발생한 스톡아웃 이벤트의 발생 존, 머신 타입 및 타임스탬프를 역추적한다.

### FR-02: CUD 약정 및 온디맨드 Reservation 대조
- **연관 BR**: `BR-02`
- **구현 상세**: `gcloud compute commitments list`와 `gcloud compute reservations list` 출력을 파싱하여 머신 패밀리(`-m`/`--machine-families`)별 CUD 약정 vCPU 총량과 물리적 Reservation 확보 vCPU 총량을 비교하고 커버리지 비율 및 무방비 약정(Unreserved CUD)을 산출한다.

### FR-03: Future Reservation 상태 파싱 및 미제출 식별
- **연관 BR**: `BR-03`
- **구현 상세**: `gcloud compute future-reservations list` 응답에서 각 신청 건의 상태(`DRAFTING`, `SUBMITTED`, `APPROVED`)를 파싱하고 제출이 누락된 `DRAFTING` 항목을 위험 대상으로 분류한다.

### FR-04: 온디맨드 예약 및 FR 제출 처방 명령어 생성
- **연관 BR**: `BR-04`
- **구현 상세**: 무방비 CUD 해소를 위한 온디맨드 Reservation 생성 CLI와 `DRAFTING` FR 항목을 심사 단계로 넘기는 `gcloud compute future-reservations submit` 복구 명령어를 자동 조합한다.

### FR-05: 마크다운 진단 리포트(`report.md`) 렌더링 및 저장
- **연관 BR**: `BR-05`
- **구현 상세**: 스톡아웃 요약, CUD 커버리지 표, FR 미제출 목록 및 복구 처방 명령어를 표준 마크다운 형식의 `report.md`로 자동 생성 및 덮어쓴다.

### FR-06: 자동화 파이프라인용 JSON 구조화 출력
- **연관 BR**: `BR-06`
- **구현 상세**: `--json` 플래그 지정 시 프로젝트, 리전, 스톡아웃 건수, CUD 커버리지 및 FR 상태 딕셔너리를 유효한 UTF-8 JSON 문자열로 표준 출력한다.

### FR-07: 처방 CLI 4대 표준 라벨 주입
- **연관 BR**: `BR-07`
- **구현 상세**: 생성되는 온디맨드 예약 및 리소스 처방 명령어에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gce-reservation-guard`, `env=sample`, `created-by=customer-engineer`) 플래그를 누락 없이 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 GCP 프로젝트 ID | `-p`/`--project` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `REGION` | 점검 대상 리전 | `-r`/`--region` > `.env` > `gcloud config get-value compute/region` > `asia-northeast3` |
| `MACHINE_FAMILIES` | 점검 대상 머신 패밀리 목록(콤마 구분) | `-m`/`--machine-families` > `.env` > 기본값 `n4,n2,g2,a2` |
| `INSPECT_DAYS` | 스톡아웃 감사 로그 조회 기간(일) | `-d`/`--days` > `.env` > 기본값 `14` |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

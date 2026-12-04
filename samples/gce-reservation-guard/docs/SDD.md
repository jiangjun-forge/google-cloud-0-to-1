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

본 문서는 Compute Engine 리전 용량 고갈(`ZONE_RESOURCE_POOL_EXHAUSTED`) 감사 로그를 역추적하고, CUD 약정 대비 물리적 Reservation 확보율과 Future Reservation(FR) 미제출(`DRAFTING`) 상태를 교차 진단하는 시스템 아키텍처와 비기능 거버넌스 규약을 정의한다. 비즈니스 배경은 [BRD](BRD.md)에서, 세부 CLI 옵션과 구현 명세는 [TDD](TDD.md)에서 다룬다.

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

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **최소 IAM 권한 준수** | 읽기 전용 진단 스크립트로서 `roles/compute.viewer` 및 `roles/logging.viewer` 권한만 요구한다. |
| **NFR-02** | **순수 Python 단일 실행 및 가상 모드 지원** | 외부 복잡한 도구 없이 `python diagnose.py --dry-run` 가상 실행 및 비대화형 CI/CD 실행을 안정적으로 지원한다. |
| **NFR-03** | **민감 정보 비식별화 및 보안 규약** | 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며(`sample-project-id` 가명 사용), 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다. |
| **NFR-04** | **표준 리소스 라벨링 및 기본 리전 규약** | 온디맨드 Reservation 등 리소스 생성 명령어에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gce-reservation-guard`, `env=sample`, `created-by=customer-engineer`)을 누락 없이 포함하고 기본 리전으로 `asia-northeast3`를 준수한다. |

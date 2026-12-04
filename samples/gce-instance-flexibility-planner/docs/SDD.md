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

# 시스템 설계서 (SDD): Compute Engine 및 GKE 인스턴스 유연성 및 스톡아웃 방어 설계기

본 문서는 `ZONE_RESOURCE_POOL_EXHAUSTED` 하드웨어 용량 부족에 대응하기 위해 GKE Custom ComputeClass(CCC)와 Compute Engine Regional MIG `instanceSelections` 다중 머신 랭킹 정책을 설계하는 시스템 아키텍처와 비기능 거버넌스 규약을 정의한다. 비즈니스 배경은 [BRD](BRD.md)에서, 세부 CLI 옵션과 구현 명세는 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: Orchestration & Ingress (오케스트레이션)"]
        KubernetesPod["GKE 워크로드 파드 (Pending 방어)"]
        BatchJob["Compute Engine 대규모 배치/분석 작업"]
        DevOps["인프라 아키텍트 / DevOps 팀"]
    end

    subgraph Layer2["Layer 2: Flexibility & Selection Policy (유연성 정책)"]
        CCC_Policy["GKE Custom ComputeClass (Active Migration 내장)"]
        MIG_Selection["Regional MIG instanceSelections 다중 랭킹 정책"]
        FlexCUD["금액 기반 Compute Flexible CUD 약정 풀"]
    end

    subgraph Layer3["Layer 3: Diagnostic & Autoscaling Runtime (런타임 제어)"]
        GKEAutoscaler["GKE 노드 오토스케일러 (NAP)"]
        MIGAutoscaler["Compute Engine Regional MIG 오토스케일러"]
        PlannerCLI["diagnose.py 유연성 프로파일러 및 매니페스트 생성기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & Hardware Zones (물리 머신 풀)"]
        Rank1_N4["Rank 1: N4 (Emerald Rapids 최신 고성능)"]
        Rank2_C4A["Rank 2: C4A (Google Axion ARM 고효율)"]
        Rank3_N2D["Rank 3: N2D (AMD EPYC 범용)"]
        Rank4_N2["Rank 4: N2 (Intel Xeon 안정 범용)"]
        Rank5_C3["Rank 5: C3 (컴퓨팅 최적화 폴백)"]
    end

    DevOps --> PlannerCLI
    PlannerCLI --> CCC_Policy
    PlannerCLI --> MIG_Selection
    PlannerCLI --> ReportOutput
    KubernetesPod --> CCC_Policy
    CCC_Policy --> GKEAutoscaler
    BatchJob --> MIG_Selection
    MIG_Selection --> MIGAutoscaler
    GKEAutoscaler --> Rank1_N4
    Rank1_N4 -.->|"스톡아웃 시 자동 폴백"| Rank2_C4A
    Rank2_C4A -.-> Rank3_N2D
    Rank3_N2D -.-> Rank4_N2
    Rank4_N2 -.-> Rank5_C3
    MIGAutoscaler --> Rank1_N4
    FlexCUD -.->|"모든 머신 패밀리 할인 공통 적용"| Rank1_N4
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor DevOps as 인프라 아키텍트 / DevOps 엔지니어
    participant CLI as 진단 CLI (diagnose.py)
    participant GKE as GKE API (클러스터 및 노드 풀)
    participant GCE as Compute Engine API (MIG 및 템플릿)
    participant Catalog as 머신 동등 사양 카탈로그 (SHAPE_CATALOG)
    participant Report as 진단 리포트 생성기 (report.md)

    DevOps->>CLI: python diagnose.py --dry-run

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 사내 단일 머신 고착 취약점 스캔
    CLI->>GKE: nodePools.list(cluster="production-cluster")
    GKE-->>CLI: NodePoolList (단일 머신 타입 고착 노드 풀 식별)
    CLI->>GCE: instanceGroupManagers.list(region="asia-northeast3")
    GCE-->>CLI: MIGList (instanceFlexibilityPolicy 결여 식별)
    end

    rect rgb(245, 240, 255)
    note right of Catalog: 2단계: 동등 사양 머신 패밀리 5단계 랭킹 산출
    CLI->>Catalog: lookup_profile(cores=8, memory_ratio="1:4")
    Catalog-->>CLI: RankedList (N4 -> C4A Axion -> N2D -> N2 -> C3)
    end

    rect rgb(255, 245, 240)
    note right of Report: 3단계: CCC 매니페스트 및 MIG 정책 생성
    CLI->>Report: build_compute_class_yaml(RankedList, activeMigration=True)
    CLI->>Report: build_mig_instance_selections(RankedList)
    CLI->>Report: generate_markdown_report()
    Report-->>DevOps: 취약점 표, CCC YAML, MIG CLI 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

- **핵심 설계 원리 (Core Design Rationale)**: 단일 머신 패밀리(N2 등)와 단일 존에 인프라가 고착되면 스톡아웃 발생 시 GKE 파드 Pending 적체와 MIG 스케일아웃 실패가 발생한다. 본 도구는 동등 사양 프로필 엔진(`SHAPE_CATALOG`)으로 N4, C4A, N2D, N2, C3 5단계 우선순위 랭킹을 산출하고, GKE Custom ComputeClass(`activeMigration.optimizeRulePriority: true`), Compute Engine Regional MIG `instanceSelections`, 대규모 단기 배치용 `bulkInsert` API, 금액 기반 Flex CUD 및 Fluid Compute 크로스 리전 네트워킹 전략을 결합한다.
- **보안 및 최소 권한 경계**: 본 도구는 순수 읽기 전용으로 동작하며 `roles/compute.viewer`와 `roles/container.viewer`만 요구한다. 산출된 YAML 매니페스트와 CLI 명령어는 운영자의 검토 및 승인 후 배포하는 분리된 변경 경계를 유지한다.
- **복원력 및 폴백 설계**: `--dry-run` 모드에서 외부 GCP API 호출 없이 `sample-project-id` 가명으로 1초 이내에 진단과 매니페스트 생성을 검증한다. 비대화형 환경(`not sys.stdin.isatty()`)에서는 입력 대기 없이 기본 리전(`asia-northeast3`)과 기준 머신 타입을 자동 채택한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **최소 IAM 권한 준수** | 읽기 전용 진단 스크립트로서 `roles/compute.viewer` 및 `roles/container.viewer` 권한만 요구하며 운영 클러스터나 인스턴스를 무단 변경하지 않는다. |
| **NFR-02** | **순수 Python 단일 실행 및 비대화형 호환** | `python diagnose.py` 직접 실행 체계로 Linux, macOS, Cloud Shell 환경에서 동작하며 비대화형 파이프라인에서도 입력 대기 없이 종료한다. |
| **NFR-03** | **가상 실행 및 민감 정보 비식별화** | `--dry-run` 실행 시 외부 API 호출 없이 1초 내에 검증 가능하며, 실제 프로젝트 ID 대신 `sample-project-id` 가명과 Bare URL 괄호 병기 규약을 준수한다. |
| **NFR-04** | **자원 거버넌스, 표준 라벨링 및 기본 리전** | 생성되는 모든 GKE 노드 풀 및 Compute Engine MIG 리소스에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gce-instance-flexibility-planner`, `env=sample`, `created-by=customer-engineer`)을 적용하고 기본 배포 리전으로 `asia-northeast3`를 준수한다. |

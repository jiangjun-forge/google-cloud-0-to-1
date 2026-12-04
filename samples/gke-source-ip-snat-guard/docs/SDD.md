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

# 시스템 설계서 (SDD): GKE 소스 IP(Client IP) 보존 및 SNAT/부하 불균형 진단기 (`gke-source-ip-snat-guard`)

본 문서는 `gke-source-ip-snat-guard`의 4계층 시스템 런타임 토폴로지, 종단간 제어 시퀀스, 2-Hop SNAT 및 Pod Hotspotting 방지 설계 원리, 보안 경계 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md), 상세 CLI 옵션과 구현 명세는 [TDD](TDD.md)를 참조한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

Passthrough NLB를 경유해 GKE 노드로 인입되는 트래픽의 원본 Client IP 보존 경로(`externalTrafficPolicy: Local` + GKE Weighted Load Balancing)와 `Cluster` 모드 SNAT 유실 경로를 대조 진단하는 4계층 토폴로지다.

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: Client Ingress & Raw Packets (클라이언트 인그레스)"]
        ExternalUser["외부 사용자 / 내부 클라이언트 (원본 Client IP 보유)"]
        SecOps["보안 감사관 / 인프라 엔지니어"]
    end

    subgraph Layer2["Layer 2: Network Load Balancing Boundary (L4 로드 밸런싱)"]
        PassthroughNLB["Internal / External Passthrough NLB (DSR 모드)"]
        HealthCheck["NLB 노드 헬스 체크 프로브"]
    end

    subgraph Layer3["Layer 3: GKE Node & Kube-Proxy Runtime (GKE 노드 런타임)"]
        LocalPolicy["externalTrafficPolicy: Local (kube-proxy 2-Hop SNAT 방지)"]
        WeightedLB["GKE Weighted Load Balancing (파드 수 비례 가중치)"]
        ClusterPolicy["externalTrafficPolicy: Cluster (2-Hop SNAT 위험)"]
        GuardCLI["diagnose.py 소스 IP 및 파드 편차 진단기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend Pods & Audit Logs (백엔드 파드)"]
        BackendPod1["백엔드 파드 (원본 Client IP 정상 수신)"]
        BackendPod2["백엔드 파드 (부하 집중 Hotspotting 방지)"]
        AuditLog["보안 감사 로그 (로그인/결제 시 원본 IP 기록)"]
    end

    ExternalUser --> PassthroughNLB
    PassthroughNLB --> LocalPolicy
    PassthroughNLB -.->|"잘못된 구성 시"| ClusterPolicy
    LocalPolicy --> WeightedLB
    WeightedLB --> BackendPod1
    WeightedLB --> BackendPod2
    BackendPod1 --> AuditLog
    BackendPod2 --> AuditLog
    SecOps --> GuardCLI
    GuardCLI --> PassthroughNLB
    GuardCLI --> LocalPolicy
    GuardCLI --> WeightedLB
    GuardCLI --> ReportOutput
    HealthCheck --> LocalPolicy
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

Passthrough NLB를 경유하는 GKE 워크로드의 `externalTrafficPolicy`와 노드 간 파드 분산 상태를 점검하여 kube-proxy 2-Hop SNAT로 인한 원본 Client IP 유실과 Local 전환 시의 Pod Hotspotting 위험을 진단하고 최적 Kubernetes 매니페스트를 처방한다.

```mermaid
sequenceDiagram
    actor SecOps as 보안 감사관 / 인프라 엔지니어
    participant Client as 외부 클라이언트 (원본 IP: 203.0.113.195)
    participant NLB as Passthrough NLB (L4 DSR)
    participant Node as GKE 워커 노드 (kube-proxy)
    participant Pod as 백엔드 파드
    participant CLI as 진단 CLI (diagnose.py)
    participant Report as 진단 리포트 생성기 (report.md)

    Client->>NLB: TCP SYN (원본 Client IP 보유)
    NLB->>Node: 패킷 포워딩 (DSR 모드)
    alt externalTrafficPolicy: Cluster (2-Hop SNAT)
        Node->>Node: 파드가 타 노드에 있어 2-Hop 중계 및 SNAT 실행
        Node->>Pod: 전달 패킷 (출발지 IP가 노드 사설 IP로 변조됨)
    else externalTrafficPolicy: Local (Client IP 보존)
        Node->>Pod: 로컬 파드로 직접 전달 (출발지 IP 203.0.113.195 보존)
    end

    rect rgb(240, 245, 255)
    note right of CLI: 진단 단계: 서비스 및 노드별 파드 분산 감사
    SecOps->>CLI: python diagnose.py --dry-run
    CLI->>Node: k8s Service spec (externalTrafficPolicy 확인)
    CLI->>Node: Pod / Node 매핑 (노드별 파드 수 편차 및 미배치 노드 확인)
    CLI->>CLI: SNAT 위험, 트래픽 드롭, Hotspotting 여부 종합 판정
    CLI->>Report: generate_markdown_report()
    Report-->>SecOps: 종합 진단 표, k8s 패치 YAML 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- GKE 서비스 기본값(`externalTrafficPolicy: Cluster`)은 파드가 없는 노드로 패킷이 유입될 때 kube-proxy가 타 노드로 2-Hop 중계하면서 SNAT를 수행하므로, 백엔드 감사 로그에 원본 Client IP 대신 워커 노드 사설 IP가 기록되는 보안 감사 결함을 유발한다.
- `externalTrafficPolicy: Local` 전환 시 원본 IP는 보존되나, 노드별 파드 수가 불균등하면 특정 파드에 트래픽이 집중(Pod Hotspotting)된다. 본 도구는 `networking.gke.io/weighted-load-balancing: "true"` 애노테이션과 `topologySpreadConstraints` 조합 적용 여부를 교차 점검해 IP 보존과 균등 분산을 동시 달성하도록 안내한다.

### 보안 경계 및 복원력 설계
- **읽기 전용 감사 경계**: `roles/container.viewer` 최소 권한으로 Kubernetes Service 및 Pod 분산 상태만 읽기 전용 조회한다.
- **비대화형 및 가상 실행 복원력**: `sys.stdin.isatty()` 검증으로 자동화 환경 입력 대기를 차단하고, `--dry-run` 및 `--json` 플래그로 클러스터 접근 없이 진단 로직과 출력 스키마를 즉시 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **최소 IAM 권한 준수** | 진단에 필요한 최소 권한(`roles/container.viewer`)만을 요구하며, 불필요한 쓰기 권한을 강제하지 않는다. |
| **NFR-02** | **비대화형 환경 호환성 (CI/CD Ready)** | `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다. |
| **NFR-03** | **민감 정보 비식별화 및 보안 규약** | 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다. |
| **NFR-04** | **리포트 절대 경로 저장 보장** | `report.md` 저장 시 스크립트 실행 작업 디렉터리(`cwd`)와 무관하게 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 파일 유실을 방지한다. |

### 거버넌스 및 리전 정책
- **4대 필수 표준 라벨**: GKE 클러스터 및 LoadBalancer 리소스 생성 시 `managed-by=google-cloud-0-to-1`, `scenario=gke-source-ip-snat-guard`, `env=sample`, `created-by=customer-engineer` 라벨을 주입한다.
- **기본 배포 리전**: GKE 클러스터 기본 리전은 `asia-northeast3`을 적용한다.

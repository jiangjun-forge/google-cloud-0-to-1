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

# 시스템 설계서 (SDD): Multi-Cluster GKE Inference Gateway 라우팅 및 L7 제어 평면 진단기 (`gke-multi-cluster-inference-gateway`)

본 문서는 `gke-multi-cluster-inference-gateway`의 4계층 시스템 런타임 토폴로지, 종단간 제어 시퀀스, 1홉 플랫 직결 아키텍처 설계 원리, 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

단일 글로벌 Anycast VIP 기반 Global External Application Load Balancer와 Container-native NEG, Hybrid NEG, Internet NEG를 결합해 다중 리전 및 멀티 클라우드 GPU 클러스터로 1홉 플랫 직결하는 4계층 토폴로지다.

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: Global Client Ingress (글로벌 인그레스)"]
        GlobalUsers["전 세계 AI/LLM 클라이언트 트래픽"]
        SingleVIP["단일 Anycast 글로벌 고정 IPv4/IPv6 VIP"]
    end

    subgraph Layer2["Layer 2: Global L7 Routing & Policy Boundary (L7 제어 평면)"]
        GlobalALB["Global External Application Load Balancer"]
        URLMap["URL Map 라우팅 규칙 (가중치 기반 분배)"]
        TrafficPolicy["LEAST_REQUEST & 실시간 KV-Cache 신호 (40% 임계치 오버플로)"]
        CircuitBreaker["이상치 탐지(Outlier Detection) 및 서킷 브레이커"]
    end

    subgraph Layer3["Layer 3: Serving & Endpoint Runtime (1홉 플랫 직결 런타임)"]
        HybridNEG["Hybrid NEG (Direct Interconnect / VPN)"]
        InternetNEG["Internet NEG (타 클라우드 EKS/AKS 라이선스 프리 직결)"]
        ClusterNEG["Container-native NEG (동일 VPC 클러스터 직결)"]
        AuditCLI["diagnose.py 1홉 직결 L7 제어 평면 감사기"]
    end

    subgraph Layer4["Layer 4: Target Backend & Hardware Zones (분산 GPU 클러스터)"]
        GKE_Seoul["GKE 서울 클러스터 (NVIDIA L4 서빙)"]
        GKE_Tokyo["GKE 도쿄 클러스터 (NVIDIA A100 서빙)"]
        External_EKS["AWS EKS / 타 클라우드 GPU 클러스터"]
        OnPrem_Farm["온프레미스 사내 AI GPU 팜"]
    end

    GlobalUsers --> SingleVIP
    SingleVIP --> GlobalALB
    GlobalALB --> URLMap
    URLMap --> TrafficPolicy
    TrafficPolicy --> CircuitBreaker
    CircuitBreaker --> ClusterNEG
    CircuitBreaker --> HybridNEG
    CircuitBreaker --> InternetNEG
    ClusterNEG --> GKE_Seoul
    ClusterNEG --> GKE_Tokyo
    InternetNEG --> External_EKS
    HybridNEG --> OnPrem_Farm
    AuditCLI --> GlobalALB
    AuditCLI --> URLMap
    AuditCLI --> CircuitBreaker
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

글로벌 Anycast VIP로 인입된 추론 요청을 L7 트래픽 정책과 KV-Cache 신호 기반으로 분산 GPU 클러스터에 1홉 직결 라우팅하며, 진단 CLI가 8대 아키텍처 항목을 감사한다.

```mermaid
sequenceDiagram
    actor Architect as AI 인프라 아키텍트 / SRE
    participant Client as 전 세계 AI/LLM 클라이언트
    participant ALB as Global External ALB (Anycast VIP)
    participant Policy as L7 Traffic Policy (LEAST_REQUEST / KV-Cache)
    participant NEG as NEG (Container-native / Hybrid / Internet)
    participant GPU as 분산 GPU 클러스터 (GKE / 타 클라우드)
    participant CLI as 진단 CLI (diagnose.py)
    participant Report as 진단 리포트 생성기 (report.md)

    Client->>ALB: POST /v1/chat/completions (단일 Anycast VIP)
    ALB->>Policy: 가중치 및 실시간 KV-Cache 신호 대조 (40% 임계치)
    Policy->>NEG: 1홉 플랫 직결 라우팅
    NEG->>GPU: 인퍼런스 요청 전달 (프록시 중계 배제)
    GPU-->>Client: 토큰 스트리밍 반환 (TTFT 단축)

    rect rgb(240, 245, 255)
    note right of CLI: 진단 단계: L7 제어 평면 및 8대 아키텍처 항목 감사
    Architect->>CLI: python diagnose.py --dry-run
    CLI->>ALB: urlMaps.list() & backendServices.list()
    ALB-->>CLI: Topologies (Anycast 직결 여부, Outlier Detection, 타임아웃)
    CLI->>CLI: 다계층 메시 중계 병목 및 Fleet 라이선스 비용 누수 판정
    CLI->>Report: generate_markdown_report()
    Report-->>Architect: 완제품 아키텍처 조견표 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- 다계층 Istio 서비스 메시 중계(허브 클러스터 -> 중간 프록시 -> 백엔드 파드)는 추가 네트워크 홉으로 TTFT(첫 토큰 지연 시간)를 늘리고 크로스 리전 Egress 비용과 GKE Fleet 관리 라이선스 과금을 유발한다.
- Global External Application Load Balancer에서 개별 GKE 및 타 클라우드 엔드포인트로 Container-native, Hybrid, Internet NEG를 통해 1홉 플랫 직결하고, `LEAST_REQUEST` 및 실시간 KV-Cache 40% 임계치 오버플로, 이상치 탐지(Outlier Detection), 600초 이상 스트리밍 백엔드 타임아웃을 결합해 지연과 장애 전파를 차단한다.
- 공식 3대 제약 조건(동일 VPC 요건, 백엔드 서비스당 최대 50개 NEG 제한, Model Armor 미지원 구간에 대한 Cloud Armor WAF 보완)을 8대 점검 항목(`CHK-01`~`CHK-08`)으로 일괄 감사한다.

### 보안 경계 및 복원력 설계
- **읽기 전용 감사 경계**: `roles/compute.viewer` 최소 권한으로 로드 밸런서, URL Map, 백엔드 서비스 및 NEG 구성만 조회하며 운영 트래픽에 영향을 주지 않는다.
- **비대화형 및 가상 실행 지원**: `--dry-run` 모드에서 17개 분산 클러스터 모의 데이터로 1초 내에 As-Is 대비 To-Be 비교 리포트를 생성하고 `--json` 출력으로 자동화 파이프라인에 연계한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 읽기 전용 인프라 진단 도구로서 `roles/compute.viewer` 권한만 요구하며 불필요한 쓰기 권한을 강제하지 않는다.
- **NFR-02 (가상 실행 모드 (`--dry-run`))**: 실제 GCP 호출 없이도 17개 분산 클러스터를 가정한 모의 실행 환경에서 1초 만에 완제품 분석 리포트를 생성한다.
- **NFR-03 (크로스 플랫폼 단일 실행 및 보안 규약)**: 쉘 래퍼 없이 `python diagnose.py` 단일 명령으로 Linux, macOS, Cloud Shell 환경에서 동작하며 PII를 하드코딩하지 않는다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: `report.md` 저장 시 스크립트 실행 작업 디렉터리(`cwd`)와 무관하게 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 파일 유실을 방지한다.

### 거버넌스 및 리전 정책
- **4대 필수 표준 라벨**: GKE 클러스터 및 Global ALB 백엔드 서비스 생성 시 `managed-by=google-cloud-0-to-1`, `scenario=gke-multi-cluster-inference-gateway`, `env=sample`, `created-by=customer-engineer` 라벨을 주입한다.
- **기본 배포 리전**: 일반 GKE 클러스터 배포 기본 리전은 `asia-northeast3`, 글로벌 L7 제어 평면은 `global` Anycast VIP를 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (글로벌 L7 로드 밸런서 및 URL Map 라우팅 토폴로지 진단) | **FR-01** (글로벌 L7 로드 밸런서 및 URL Map 라우팅 규칙 감사) | `diagnose.py` (`audit_alb_and_url_maps`) |
| **BR-02** (GPU 백엔드 부하 분산, KV-Cache 및 타임아웃 점검) | **FR-02** (백엔드 서비스 및 로드 밸런싱 알고리즘 검사) | `diagnose.py` (`audit_backend_services`) |
| **BR-03** (서킷 브레이커 및 이상치 탐지 정책 감사) | **FR-03** (서킷 브레이커 및 이상치 탐지 감사) | `diagnose.py` (`audit_backend_services`) |
| **BR-04** (하이브리드 및 인터넷 NEG 멀티 클라우드 직결 검증) | **FR-04** (하이브리드 및 인터넷 NEG 구성 무결성 검증) | `diagnose.py` (`audit_neg_endpoints`) |
| **BR-05** (지연 단축 및 비용 비교 완제품 리포트 자동 생성) | **FR-05** (원클릭 완제품 리포트 및 복구 처방 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-06** (공식 GKE Inference Gateway 3대 제약 준수 및 우회 처방) | **FR-06** (공식 3대 제약 조건 감사) | `diagnose.py` (`audit_official_constraints`) |
| **BR-07** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-07** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (글로벌 L7 로드 밸런서 및 URL Map 라우팅 토폴로지 진단) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-02** (GPU 백엔드 부하 분산, KV-Cache 및 타임아웃 점검) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (서킷 브레이커 및 이상치 탐지 정책 감사) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-04** (하이브리드 및 인터넷 NEG 멀티 클라우드 직결 검증) | **NFR-02** (가상 실행 모드) |
| **BR-05** (지연 단축 및 비용 비교 완제품 리포트 자동 생성) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-06** (공식 GKE Inference Gateway 3대 제약 준수 및 우회 처방) | **NFR-03** (크로스 플랫폼 단일 실행 및 보안 규약) |
| **BR-07** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (크로스 플랫폼 단일 실행 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 글로벌 L7 로드 밸런서 및 URL Map 라우팅 규칙 감사
- **연관 BR**: `BR-01`
- **구현 상세**: `gcloud compute url-maps list` 및 `describe`를 통해 분산 GPU 클러스터 대상 라우팅 정책(RouteRules / PathMatchers)과 가중치 기반 라우팅(Weight-based Split) 합계(100% 일치성)를 검증한다.

### FR-02: 백엔드 서비스 및 로드 밸런싱 알고리즘 검사
- **연관 BR**: `BR-02`
- **구현 상세**: 각 GPU 백엔드 서비스의 `localityLbPolicy`(`LEAST_REQUEST`), GKE Inference Gateway 실시간 KV-Cache 사용률 신호(40% 임계치 도달 시 타 리전 자동 오버플로) 및 스트리밍 추론 백엔드 타임아웃(`timeoutSec >= 600`) 구성 여부를 점검한다.

### FR-03: 서킷 브레이커 및 이상치 탐지(Outlier Detection) 감사
- **연관 BR**: `BR-03`
- **구현 상세**: 특정 GPU 클러스터의 연속 5xx 에러 또는 지연 발생 시 트래픽을 즉시 정상 타 클러스터로 넘기는 서킷 브레이커 및 이상치 탐지 정책 구성 여부를 점검한다.

### FR-04: 하이브리드 및 인터넷 NEG(Network Endpoint Group) 구성 무결성 검증
- **연관 BR**: `BR-04`
- **구현 상세**: 타 클라우드(EKS, 온프레미스 GPU 팜 등) 엔드포인트를 GKE Fleet 라이선스 비용 없이 Anycast VIP로 직결 수용하기 위한 Hybrid 및 Internet NEG 상태를 점검한다.

### FR-05: 원클릭 완제품 리포트(`report.md`) 및 복구 처방 생성
- **연관 BR**: `BR-05`
- **구현 상세**: 아키텍처 전환 전후 지연 시간(TTFT) 및 라이선스 비용 비교 조견표를 포함한 표준 마크다운 리포트(`report.md`)와 실행 가능한 `gcloud` 최적화 명령어를 자동 생성한다.

### FR-06: 공식 3대 제약 조건 감사 (Same VPC, 50 NEG Limit, Model Armor)
- **연관 BR**: `BR-06`
- **구현 상세**: 동일 VPC 요건(`CHK-06`), 백엔드 서비스당 최대 50개 NEG 제한(`CHK-07`), Model Armor 미지원 구간에 대한 Cloud Armor WAF 보완책(`CHK-08`)을 정밀 감사한다.

### FR-07: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-07`
- **구현 상세**: GKE 클러스터 및 Global ALB 백엔드 서비스 생성 시 `managed-by=google-cloud-0-to-1`, `scenario=gke-multi-cluster-inference-gateway`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 GCP 프로젝트 ID | 미지정 시 `gcloud config get-value project` 자동 감지 |
| `URL_MAP_NAME` | 진단 대상 Global External ALB URL Map 이름 | 미지정 시 프로젝트 내 URL Map 자동 탐지 |
| `INFERENCE_PATH` | L7 경로 매칭 감사 대상 추론 엔드포인트 경로 | `/v1/chat/completions` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

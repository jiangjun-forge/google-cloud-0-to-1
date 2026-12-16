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

# 시스템 설계서 (SDD): Cloud Run Direct VPC Egress 구성 및 네트워크 연결성 진단기

본 문서는 `cloud-run-direct-vpc-egress-checker`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 및 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Traffic Ingress (트래픽 계층)"]
        ExternalTraffic["외부 HTTPS 클라이언트 트래픽"]
        NetworkAdmin["네트워크 관리자 / SRE 팀"]
    end

    subgraph Layer2["Layer 2: Network & Routing Boundary (네트워크 경계)"]
        DirectEgress["Direct VPC Egress 인터페이스"]
        VPCSubnet["VPC 서브넷 (CIDR 가용 IP 풀)"]
        PGA["Private Google Access (사설 구글 API 라우팅)"]
        CloudNAT["Cloud NAT 게이트웨이 (외부 아웃바운드 인터넷)"]
    end

    subgraph Layer3["Layer 3: Serving & Diagnostic Runtime (런타임 분석)"]
        CloudRunInstance["Cloud Run 컨테이너 인스턴스 (수평 확장)"]
        DiagnosticCLI["diagnose.py 네트워크 정합성 분석기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & Destinations (대상 백엔드)"]
        OnPremDB["사설 온프레미스 데이터베이스 / Cloud SQL"]
        GoogleServices["Google 사설 API (Cloud Storage, BigQuery)"]
        ExternalAPI["외부 써드파티 결제/웹훅 API"]
    end

    ExternalTraffic --> CloudRunInstance
    CloudRunInstance --> DirectEgress
    DirectEgress --> VPCSubnet
    VPCSubnet --> PGA
    VPCSubnet --> CloudNAT
    PGA --> GoogleServices
    VPCSubnet --> OnPremDB
    CloudNAT --> ExternalAPI
    NetworkAdmin --> DiagnosticCLI
    DiagnosticCLI --> DirectEgress
    DiagnosticCLI --> VPCSubnet
    DiagnosticCLI --> ReportOutput
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor SRE as 네트워크 / SRE 엔지니어
    participant CLI as 진단 CLI (diagnose.py)
    participant RunAPI as Cloud Run API (서비스 이그레스 확인)
    participant ComputeAPI as Compute Engine API (서브넷 및 라우팅)
    participant NATAPI as Cloud NAT API (게이트웨이 검증)
    participant Report as 진단 리포트 생성기 (report.md)

    SRE->>CLI: python diagnose.py --dry-run

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: Cloud Run 이그레스 방식 식별
    CLI->>RunAPI: services.list(location="asia-northeast3")
    RunAPI-->>CLI: ServiceList (vpc-egress 구성, 서브넷 명칭, egress 설정)
    CLI->>CLI: 레거시 VPC Connector vs Direct VPC Egress 판별
    end

    rect rgb(245, 240, 255)
    note right of ComputeAPI: 2단계: 서브넷 가용 IP 및 PGA 설정 검증
    CLI->>ComputeAPI: subnets.get(subnetId="sub-run-prod-01")
    ComputeAPI-->>CLI: SubnetMetadata (ipCidrRange, privateIpGoogleAccess)
    CLI->>CLI: 최대 컨테이너 스케일 대비 가용 IP 고갈 위험도 산출
    end

    rect rgb(255, 245, 240)
    note right of NATAPI: 3단계: 외부 인터넷 아웃바운드 라우팅 점검
    CLI->>NATAPI: routers.nats.list(region="asia-northeast3")
    NATAPI-->>CLI: NATGateways (해당 서브넷 매핑 여부)
    CLI->>Report: generate_markdown_report(DiagnosticResults)
    Report-->>SRE: 네트워크 정합성 표, gcloud 조치 명령 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **Direct VPC Egress 전환 정합성 검증**: 기존 Serverless VPC Access 커넥터의 처리량 병목, Cold Start 지연 및 고정 VM 비용을 제거하기 위해 서비스별 이그레스 모드를 전수 분류한다.
- **서브넷 IP 고갈, PGA, Cloud NAT 3중 교차 검증**: Direct VPC Egress는 컨테이너 인스턴스마다 서브넷 사설 IP를 직접 소비하므로, 서비스의 `maxScale` 대비 서브넷 CIDR 가용 IP 부족 위험(`/28` 등), Google 사설 API 호출용 `Private Google Access`(PGA) 활성화 여부, `all-traffic` 라우팅 시 `Cloud NAT` 게이트웨이 매핑 여부를 일괄 검증한다.
- **공식 참조 문서**:
  - Cloud Run Direct VPC Egress 설정 가이드 ( https://cloud.google.com/run/docs/configuring/vpc-direct-vpc )
  - VPC 네트워크 연결 옵션 비교 ( https://cloud.google.com/run/docs/configuring/connecting-vpc )
  - Private Google Access 개요 ( https://cloud.google.com/vpc/docs/private-google-access )

### 보안 경계 및 복원력 설계
- **읽기 전용 최소 권한 감사 경계**: `roles/run.viewer` 및 `roles/compute.networkViewer` 조회 권한만 사용하며 서비스 배포 설정이나 서브넷 구성을 임의로 변경하지 않는다.
- **가상 실행 및 비대화형 복원력**: `--dry-run` 모드에서 4개 모의 서비스 시나리오(`CONNECTOR`, IP 고갈, NAT 누락, 정상 구성)를 1초 내 검증하며, 비대화형 환경(`not sys.stdin.isatty()`)에서 입력 대기 없이 동작한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance: 1 NFR = 1 Atomic Concern)

- **NFR-01 (읽기 전용 최소 IAM 권한 준수)**: `roles/compute.networkViewer`, `roles/run.viewer` 조회 권한만 요구하며 서비스 배포 설정이나 서브넷 구성을 변경하지 않는다.
- **NFR-02 (비대화형 환경 무정지 호환성)**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 및 실환경 프로젝트 비식별화)**: 소스 코드 및 출력 리포트에 실제 프로젝트 ID나 개인 식별 정보(PII)를 노출하지 않고 `sample-project-id` 가명을 적용한다.
- **NFR-04 (서울 리전 기본 Cloud Run 점검 배치)**: Cloud Run 서비스 및 서브넷 점검 기본 리전은 대한민국 서울 리전(`asia-northeast3`)을 적용한다.

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: Cloud Run 서비스 전환 및 테스트 리소스 배포 시 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=cloud-run-direct-vpc-egress-checker,env=sample,created-by=customer-engineer`).

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 대상 서비스 확정) | **FR-01** (계층형 환경 설정 탐색 및 점검 서비스 자동 확정) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (Cloud Run 이그레스 구성 유형 분류) | **FR-02** (레거시 VPC Connector 대 Direct VPC Egress 분류) | `diagnose.py` (`classify_egress_mode`) |
| **BR-03** (서브넷 CIDR 가용 IP 고갈 위험 진단) | **FR-03** (서브넷 CIDR 가용 IP 대비 `maxScale` 고갈 위험 평가) | `diagnose.py` (`check_subnet_ip_exhaustion`) |
| **BR-04** (PGA 및 Cloud NAT 라우팅 정합성 점검) | **FR-04** (`privateIpGoogleAccess` 및 `all-traffic` NAT 매핑 점검) | `diagnose.py` (`check_nat_routing`) |
| **BR-05** (가상 실행 기반 무중단 사전 검증) | **FR-05** (`--dry-run` 외부 무호출 스모크 테스트 모드) | `diagnose.py` (`get_mock_scenario`) |
| **BR-06** (Direct VPC 전환 및 네트워크 복구 CLI) | **FR-06** (`--clear-vpc-connector`, PGA 및 NAT 복구 명령 생성) | `diagnose.py` (`build_remediation_commands`) |
| **BR-07** (마크다운 진단 리포트 및 콘솔 경로 생성) | **FR-07** (`report.md` 자동 덮어쓰기 및 콘솔 Bare URL 출력) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-08** (4대 표준 리소스 라벨링 준수) | **FR-08** (서비스 전환 및 테스트 가이드 내 4대 표준 라벨 주입) | `diagnose.py`, `README.md`, `report.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 대상 서비스 확정) | **NFR-02**, **NFR-04** |
| **BR-02** (Cloud Run 이그레스 구성 유형 분류) | **NFR-01**, **NFR-04** |
| **BR-03** (서브넷 CIDR 가용 IP 고갈 위험 진단) | **NFR-01** |
| **BR-04** (PGA 및 Cloud NAT 라우팅 정합성 점검) | **NFR-01** |
| **BR-05** (가상 실행 기반 무중단 사전 검증) | **NFR-03** |
| **BR-06** (Direct VPC 전환 및 네트워크 복구 CLI) | **NFR-01** |
| **BR-07** (마크다운 진단 리포트 및 콘솔 경로 생성) | **NFR-03** |
| **BR-08** (4대 표준 리소스 라벨링 준수) | **NFR-03** |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~, 1 FR = 1 Atomic Concern)

### FR-01: 계층형 환경 설정 탐색 및 점검 서비스 자동 확정
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자 > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 대상 프로젝트, 리전(`--region`) 및 단일/전수 점검 대상 Cloud Run 서비스(`--service`)를 확정한다.

### FR-02: 레거시 VPC Connector 대 Direct VPC Egress 분류
- **연관 BR**: `BR-02`
- **구현 상세**: Cloud Run 서비스 명세에서 이그레스 구성 유형(`CONNECTOR` 대 `DIRECT_VPC`)을 식별하고 레거시 커넥터 사용 서비스를 전환 대상으로 표시한다.

### FR-03: 서브넷 CIDR 가용 IP 대비 `maxScale` 고갈 위험 평가
- **연관 BR**: `BR-03`
- **구현 상세**: Direct VPC Egress가 연결된 서브넷의 CIDR 가용 IP 수와 서비스 `maxScale`을 대조해 가용 IP 고갈 위험도를 `OK`/`WARNING`/`CRITICAL` 등급으로 판정한다.

### FR-04: `privateIpGoogleAccess` 및 `all-traffic` NAT 매핑 점검
- **연관 BR**: `BR-04`
- **구현 상세**: 연결 서브넷의 `privateIpGoogleAccess` 활성화 상태와 `all-traffic` 라우팅 서비스의 Cloud NAT 게이트웨이 매핑 정합성을 검증한다.

### FR-05: `--dry-run` 외부 무호출 스모크 테스트 모드
- **연관 BR**: `BR-05`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장 4개 Cloud Run 서비스 시뮬레이션 데이터로 1초 이내에 진단을 완주한다.

### FR-06: `--clear-vpc-connector`, PGA 및 NAT 복구 명령 생성
- **연관 BR**: `BR-06`
- **구현 상세**: 결함 서비스별 `--clear-vpc-connector` 전환 명령, `--enable-private-ip-google-access` 활성화 명령 및 Cloud NAT 생성 명령을 생성한다.

### FR-07: `report.md` 자동 덮어쓰기 및 콘솔 Bare URL 출력
- **연관 BR**: `BR-07`
- **구현 상세**: 서비스별 진단 등급 표, 복구 명령어 및 Cloud Run/VPC 콘솔 Bare URL을 담은 `report.md`를 스크립트 디렉터리 절대 경로에 자동 생성 및 덮어쓴다.

### FR-08: 서비스 전환 및 테스트 가이드 내 4대 표준 라벨 주입
- **연관 BR**: `BR-08`
- **구현 상세**: Cloud Run 서비스 업데이트 및 네트워크 인프라 처방 명령에 `managed-by=google-cloud-0-to-1`, `scenario=cloud-run-direct-vpc-egress-checker`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨을 누락 없이 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 점검 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `REGION` | Cloud Run 배포 리전 | `gcloud config get-value compute/region` 또는 기본값 `asia-northeast3` |
| `SERVICE_NAME` | 단일 점검 대상 Cloud Run 서비스 이름 | 미지정 시 리전 내 모든 서비스 전수 점검 |
| `VPC_NETWORK` | Direct VPC Egress 전환 처방용 권장 VPC 네트워크 이름 | 기본 플레이스홀더 또는 활성 네트워크 자동 감지 |
| `SUBNET_NAME` | Direct VPC Egress 전환 처방용 권장 서브넷 이름 | 서비스 연결 서브넷 자동 감지 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

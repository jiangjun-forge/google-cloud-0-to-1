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

# 시스템 설계서 (SDD): Cloud NAT 포트 고갈 및 사일런트 패킷 드롭 진단기

본 문서는 `cloud-nat-port-exhaustion-guard`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 및 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Workload Ingress (내부 워크로드)"]
        GKEPods["GKE 파드 / 컨테이너 워크로드"]
        GCEInstances["Compute Engine VM 인스턴스"]
        NetworkAdmin["네트워크 관리자 / SRE 팀"]
    end

    subgraph Layer2["Layer 2: Network & Routing Boundary (네트워크 경계)"]
        VPCSubnet["VPC 서브넷 (사설 IP 대역)"]
        CloudRouter["Cloud Router (BGP 라우팅)"]
        CloudNAT["Cloud NAT 게이트웨이 (DPA 동적 포트 할당)"]
        PublicIPPool["공인 IP 풀 (SNAT 변환 엔드포인트)"]
    end

    subgraph Layer3["Layer 3: Diagnostic & Telemetry Runtime (감사 분석 런타임)"]
        MonitoringAPI["Cloud Monitoring (nat/allocated_ports, dropped_sent_packets_count)"]
        GuardCLI["diagnose.py DPA 지연 및 OUT_OF_RESOURCES 분석기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target External APIs & Internet (외부 인터넷 백엔드)"]
        PaymentPG["외부 결제 PG사 API 엔드포인트"]
        ThirdPartySaaS["서드파티 SaaS 웹훅 및 외부 서비스"]
        DropSink["[위험] 사일런트 패킷 드롭 (OUT_OF_RESOURCES)"]
    end

    GKEPods --> VPCSubnet
    GCEInstances --> VPCSubnet
    VPCSubnet --> CloudRouter
    CloudRouter --> CloudNAT
    CloudNAT --> PublicIPPool
    PublicIPPool --> PaymentPG
    PublicIPPool --> ThirdPartySaaS
    CloudNAT -.->|"포트 고갈 시 드롭"| DropSink
    CloudNAT --> MonitoringAPI
    NetworkAdmin --> GuardCLI
    GuardCLI --> MonitoringAPI
    GuardCLI --> CloudNAT
    GuardCLI --> ReportOutput
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor SRE as 네트워크 / SRE 엔지니어
    participant Pod as GKE 파드 / Compute Engine VM
    participant NAT as Cloud NAT 게이트웨이 (DPA)
    participant Ext as 외부 PG사 / 인터넷 API
    participant Monitoring as Cloud Monitoring (NAT 텔레메트리)
    participant CLI as 진단 CLI (diagnose.py)
    participant Report as 진단 리포트 생성기 (report.md)

    Pod->>NAT: 아웃바운드 TCP SYN (외부 API 호출)
    alt 포트 고갈 및 DPA 확장 지연
        NAT-->>Pod: [사일런트 드롭] SYN 패킷 폐기 (OUT_OF_RESOURCES)
        NAT->>Monitoring: dropped_sent_packets_count 증가
        Pod-->>Pod: Connection timed out 발생
    else 정상 SNAT 변환
        NAT->>Ext: 공인 IP SNAT 변환 후 전송
        Ext-->>Pod: 200 OK 응답
    end

    rect rgb(240, 245, 255)
    note right of CLI: 진단 단계: Cloud NAT 사양 및 메트릭 역추적
    SRE->>CLI: python diagnose.py --dry-run
    CLI->>NAT: routers.get() & nats.get() (minPortsPerVm, DPA 활성화 확인)
    CLI->>Monitoring: timeSeries.list(allocated_ports, dropped_sent_packets_count)
    Monitoring-->>CLI: TelemetryData (인스턴스별 피크 포트 점유율, 드롭 건수)
    CLI->>CLI: 위험도 판정 (CRITICAL: 드롭 발생, WARNING: 80% 초과)
    CLI->>Report: generate_markdown_report()
    Report-->>SRE: 종합 진단 표, gcloud 처방 명령 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **동적 포트 할당(DPA) 확장 지연 (NET-AV-2) 역추적**: DPA가 활성화되어 있더라도 각 인스턴스는 초기에 `minPortsPerVm`(기본 64개)으로 시작하며, 버스트 트래픽 발생 시 포트 블록을 2배씩 확장(64 -> 128 -> 256 -> 512)하는 과정에 최대 240초(4분)의 전파 지연이 발생할 수 있다. 이 구간에서 발생하는 `OUT_OF_RESOURCES` 무음 폐기(Silent Drop)를 `Cloud Monitoring` 텔레메트리(`allocated_ports`, `dropped_sent_packets_count`)로 교차 규명한다.
- **클라이언트 OS 커널 SYN 재시도 한계 보완**: Linux 커널의 `net.ipv4.tcp_syn_retries`가 낮으면 Cloud NAT 포트 확장 완료 전에 애플리케이션이 연결을 포기하므로, `minPortsPerVm` 상향(예: 256 이상)과 커널 재시도 횟수 상향(6회 이상)을 병행 처방한다.
- **공식 참조 문서**:
  - Cloud NAT 포트 할당 개요 ( https://cloud.google.com/nat/docs/ports-and-addresses )
  - Cloud NAT 구성 최적화 가이드 ( https://cloud.google.com/nat/docs/tune-nat-configuration )
  - Cloud NAT 모니터링 지표 참조 ( https://cloud.google.com/nat/docs/monitoring )

### 보안 경계 및 복원력 설계
- **읽기 전용 최소 권한 경계**: `roles/monitoring.viewer` 및 `roles/compute.networkViewer` 조회 권한만 사용하며 네트워크 라우팅이나 NAT 설정을 임의로 변경하지 않는다.
- **비대화형 환경 및 가상 실행 복원력**: `sys.stdin.isatty()` 검증을 통해 CI/CD 및 백그라운드 실행 시 입력 대기 없이 첫 번째 후보를 자동 선택하며, `--dry-run` 모드에서는 외부 API 호출 없이 1초 내 진단 리포트를 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance: 1 NFR = 1 Atomic Concern)

- **NFR-01 (읽기 전용 최소 IAM 권한 준수)**: `roles/compute.networkViewer`, `roles/monitoring.viewer` 조회 권한만 요구하며 Cloud NAT 및 네트워크 구성을 변경하지 않는다.
- **NFR-02 (비대화형 환경 무정지 호환성)**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 및 실환경 프로젝트 비식별화)**: 소스 코드 및 출력 리포트에 실제 프로젝트 ID나 개인 식별 정보(PII)를 노출하지 않고 `sample-project-id` 가명을 적용한다.
- **NFR-04 (서울 리전 기본 네트워크 점검 배치)**: Cloud Router 및 Cloud NAT 점검 기본 리전은 대한민국 서울 리전(`asia-northeast3`)을 적용한다.

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: Cloud Router, Cloud NAT 게이트웨이 등 신규 네트워크 리소스 생성 시 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=cloud-nat-port-exhaustion-guard,env=sample,created-by=customer-engineer`).

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 Cloud NAT 대상 확정) | **FR-01** (계층형 환경 설정 탐색 및 Cloud Router/NAT 자동 확정) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (Cloud NAT DPA 및 패킷 드롭 교차 진단) | **FR-02** (DPA 설정 및 Cloud Monitoring 포트/드롭 텔레메트리 진단) | `diagnose.py` (`check_nat_telemetry`, `audit_port_exhaustion`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (`--dry-run` 외부 무호출 스모크 테스트 모드) | `diagnose.py` (`get_mock_telemetry`) |
| **BR-04** (DPA 최소 포트 상향 및 커널 복구 처방) | **FR-04** (`minPortsPerVm` 상향 CLI 및 `tcp_syn_retries` 처방 생성) | `diagnose.py` (`build_nat_remediation`) |
| **BR-05** (마크다운 진단 리포트 및 콘솔 경로 생성) | **FR-05** (`report.md` 자동 덮어쓰기 및 콘솔 Bare URL 출력) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-06** (4대 표준 리소스 라벨링 준수) | **FR-06** (네트워크 리소스 가이드 내 4대 표준 라벨 주입) | `diagnose.py`, `README.md`, `report.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 Cloud NAT 대상 확정) | **NFR-02**, **NFR-04** |
| **BR-02** (Cloud NAT DPA 및 패킷 드롭 교차 진단) | **NFR-01**, **NFR-04** |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** |
| **BR-04** (DPA 최소 포트 상향 및 커널 복구 처방) | **NFR-01** |
| **BR-05** (마크다운 진단 리포트 및 콘솔 경로 생성) | **NFR-03** |
| **BR-06** (4대 표준 리소스 라벨링 준수) | **NFR-03** |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~, 1 FR = 1 Atomic Concern)

### FR-01: 계층형 환경 설정 탐색 및 Cloud Router/NAT 자동 확정
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자 > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기(`sys.stdin.isatty()`) 순으로 프로젝트, 리전, Cloud Router, Cloud NAT 게이트웨이 및 조회 기간(`--days`)을 자동 확정한다.

### FR-02: DPA 설정 및 Cloud Monitoring 포트/드롭 텔레메트리 진단
- **연관 BR**: `BR-02`
- **구현 상세**: Cloud NAT 구성(`minPortsPerVm`, DPA 활성화)과 Cloud Monitoring 시계열(`allocated_ports`, `dropped_sent_packets_count`)을 교차 분석하여 `CRITICAL`(드롭 발생), `WARNING`(80% 초과), `PASS` 등급을 산출한다.

### FR-03: `--dry-run` 외부 무호출 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장 시뮬레이션 데이터(`OUT_OF_RESOURCES` 1,420건, 피크 포트 98.8%)로 1초 이내에 진단을 완주한다.

### FR-04: `minPortsPerVm` 상향 CLI 및 `tcp_syn_retries` 처방 생성
- **연관 BR**: `BR-04`
- **구현 상세**: `--enable-dynamic-port-allocation --min-ports-per-vm=256` 상향 `gcloud` 명령어와 Linux 커널 `net.ipv4.tcp_syn_retries=6` 설정 가이드를 생성한다.

### FR-05: `report.md` 자동 덮어쓰기 및 콘솔 Bare URL 출력
- **연관 BR**: `BR-05`
- **구현 상세**: 진단 완료 시 포트 점유율, 패킷 드롭 요약, 복구 명령어 및 Cloud NAT 콘솔 Bare URL을 담은 `report.md`를 스크립트 디렉터리 절대 경로에 자동 기록 및 덮어쓴다.

### FR-06: 네트워크 리소스 가이드 내 4대 표준 라벨 주입
- **연관 BR**: `BR-06`
- **구현 상세**: 신규 Cloud Router 및 Cloud NAT 게이트웨이 생성 가이드 명령어에 `managed-by=google-cloud-0-to-1`, `scenario=cloud-nat-port-exhaustion-guard`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 점검 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `REGION` | Cloud Router 및 Cloud NAT 배포 리전 | `gcloud config get-value compute/region` 또는 기본값 `asia-northeast3` |
| `ROUTER_NAME` | 점검 대상 Cloud Router 이름 | 리전 내 활성 Cloud Router 자동 감지 또는 대화형 선택 |
| `NAT_NAME` | 점검 대상 Cloud NAT 게이트웨이 이름 | 선택된 Cloud Router 하위 NAT 게이트웨이 자동 감지 |
| `LOOKBACK_DAYS` | 모니터링 시계열 조회 기간(일) | 기본값 `7` 적용 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

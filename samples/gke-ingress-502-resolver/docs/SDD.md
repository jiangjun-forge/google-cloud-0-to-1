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

# 시스템 설계서 (SDD): GKE Ingress 및 Gateway 502 Bad Gateway 원인 체인 역추적기 (`gke-ingress-502-resolver`)

본 문서는 `gke-ingress-502-resolver`의 4계층 시스템 런타임 토폴로지, 종단간 제어 시퀀스, 502 장애 원인 메커니즘, 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

Cloud Load Balancing과 GKE Container-native NEG, 방화벽 규칙, BackendConfig 및 파드 런타임 간의 4계층 통신 구조와 진단 경계다.

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Client Ingress (클라이언트 인그레스)"]
        BrowserClient["외부 웹 브라우저 / 모바일 앱 클라이언트"]
        DevOps["SRE / 클라우드 인프라 엔지니어"]
    end

    subgraph Layer2["Layer 2: Load Balancing & Security Boundary (L7 로드 밸런싱)"]
        ALB["Cloud Load Balancing (External / Internal ALB)"]
        HealthProbeRule["GCP 헬스 체크 방화벽 (35.191.0.0/16, 130.211.0.0/22)"]
        NEG["네트워크 엔드포인트 그룹 (Container-native NEG)"]
    end

    subgraph Layer3["Layer 3: Serving & Diagnostic Runtime (GKE 파드 런타임)"]
        ReadinessGate["GKE Pod Readiness Gate (cloud.google.com/neg-ready)"]
        BackendConfig["GKE BackendConfig (timeoutSec & HealthCheckConfig)"]
        PodContainers["애플리케이션 파드 (Keepalive timeout 튜닝)"]
        DiagnosticCLI["diagnose.py 4단계 체인 원인 역추적기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & Observability (로깅 및 모니터링)"]
        GKENodes["GKE 노드 풀 인프라"]
        CloudLogging["Cloud Logging (statusDetails: failed_to_pick_backend)"]
    end

    BrowserClient --> ALB
    ALB --> NEG
    HealthProbeRule --> NEG
    NEG --> ReadinessGate
    ReadinessGate --> PodContainers
    BackendConfig --> PodContainers
    PodContainers --> GKENodes
    DevOps --> DiagnosticCLI
    DiagnosticCLI --> ALB
    DiagnosticCLI --> HealthProbeRule
    DiagnosticCLI --> NEG
    DiagnosticCLI --> PodContainers
    DiagnosticCLI --> ReportOutput
    ALB -.->|"502 에러 발생 시 기록"| CloudLogging
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

GKE 로드 밸런서에서 반환되는 502 Bad Gateway 오류를 방화벽, 헬스 체크 경로, Pod Readiness Gate, Keepalive 타임아웃 4단계 체인으로 역추적하여 근본 원인을 진단하고 복구 YAML을 도출한다.

```mermaid
sequenceDiagram
    actor SRE as SRE / 인프라 엔지니어
    participant Client as 웹 브라우저 / API 클라이언트
    participant ALB as Cloud Load Balancing (ALB)
    participant FW as GCP 방화벽 규칙
    participant K8s as GKE Ingress / 파드 (NEG)
    participant CLI as 진단 CLI (diagnose.py)
    participant Report as 진단 리포트 생성기 (report.md)

    Client->>ALB: GET /api/v1/orders
    rect rgb(255, 240, 240)
    note right of ALB: 1단계: 502 Bad Gateway 장애 발생
    ALB->>K8s: TCP 연결 시도 (NEG 엔드포인트)
    K8s-->>ALB: 연결 실패 / RST (헬스 체크 실패 또는 타임아웃 역전)
    ALB-->>Client: 502 Bad Gateway (failed_to_pick_backend)
    end

    rect rgb(240, 245, 255)
    note right of CLI: 2단계: 4대 원인 체인 교차 진단
    SRE->>CLI: python diagnose.py --dry-run
    CLI->>FW: firewallRules.list(35.191.0.0/16 인그레스 허용 여부)
    CLI->>K8s: ingress/pod 검증 (Readiness Probe vs HealthCheck 경로)
    CLI->>K8s: spec.readinessGates (cloud.google.com/neg-ready 주입 여부)
    CLI->>K8s: BackendConfig 검증 (Keepalive vs ALB backend timeoutSec)
    CLI->>CLI: 4대 원인 체인 결함 판정 (CRITICAL / WARNING)
    end

    rect rgb(245, 255, 245)
    note right of Report: 3단계: 복구 BackendConfig YAML 및 리포트 작성
    CLI->>Report: generate_markdown_report()
    Report-->>SRE: 체인 진단 표, 맞춤 YAML, 방화벽 CLI 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
Cloud Load Balancing과 GKE 파드 간 502 Bad Gateway 오류는 다음 4가지 설정 불일치 체인에서 기인한다:
1. **헬스 체크 프로브 대역 방화벽 차단 (`FIREWALL_PROBE_BLOCKED`)**: GCP 상태 확인 프록시 대역(`35.191.0.0/16`, `130.211.0.0/22`)의 인그레스 트래픽이 차단되면 모든 백엔드가 Unhealthy로 판정된다.
2. **헬스 체크 요청 경로 불일치 (`HEALTH_CHECK_PATH_MISMATCH`)**: 파드 `readinessProbe`는 `/healthz`이나 GKE Ingress 기본 헬스 체크 경로가 `/`로 유지되어 404 또는 302를 반환하는 경우다.
3. **NEG Pod Readiness Gate 미충족 (`NEG_READINESS_GATE_MISSING`)**: `cloud.google.com/neg-ready` Readiness Gate가 없으면 신규 파드 롤아웃 직후 NEG 등록 완료 전 트래픽이 유입되어 502가 발생한다.
4. **백엔드 Keepalive 타임아웃 역전 (`KEEPALIVE_TIMEOUT_INVERSION`)**: 백엔드 웹 서버의 Keepalive 타임아웃(Node.js 5초, Tomcat 20초 등)이 로드 밸런서 백엔드 타임아웃(기본 30초)보다 짧으면 백엔드가 유휴 TCP 연결을 먼저 끊어 간헐적 502를 유발한다.

### 보안 경계 및 복원력 설계
- **읽기 전용 진단 경계**: `roles/container.viewer` 및 `roles/compute.networkViewer` 최소 권한으로 클러스터, 방화벽, 백엔드 서비스 메타데이터만 조회하며 리소스를 변경하지 않는다.
- **비대화형 및 가상 실행 복원력**: `sys.stdin.isatty()` 검증으로 자동화 환경 입력 대기를 방지하며, `--dry-run` 모드에서 4대 결함 시나리오와 복구 YAML을 1초 내에 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 권한(`roles/compute.networkViewer`, `roles/container.viewer`)만을 요구하며, 불필요한 쓰기 권한을 강제하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: `report.md` 저장 시 스크립트 실행 작업 디렉터리(`cwd`)와 무관하게 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 파일 유실을 방지한다.

### 거버넌스 및 리전 정책
- **4대 필수 표준 라벨**: GKE 클러스터 및 방화벽 등 인프라 리소스 생성 시 `managed-by=google-cloud-0-to-1`, `scenario=gke-ingress-502-resolver`, `env=sample`, `created-by=customer-engineer` 라벨을 주입한다.
- **기본 배포 리전**: GKE 및 Compute Engine 일반 인프라 기본 리전은 `asia-northeast3`을 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 GKE 대상 자동 탐지) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (502 Bad Gateway 4대 원인 체인 교차 진단) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`check_4_step_chain`, `diagnose_ingress`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_data`, `--dry-run`) |
| **BR-04** (복구 YAML, 방화벽 명령 및 표준 리포트 생성) | **FR-04** (직관적 콘솔 조치 가이드 및 리포트 자동 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 GKE 대상 자동 탐지) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (502 Bad Gateway 4대 원인 체인 교차 진단) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |
| **BR-04** (복구 YAML, 방화벽 명령 및 표준 리포트 생성) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--cluster`, `--config`, `--dry-run`, `--ingress`, `--location`, `--namespace`, `--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 클러스터 및 대상 리소스를 자동 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: 방화벽 프로브 대역, 헬스 체크 경로 일치성, NEG Readiness Gate, Keepalive 타임아웃 4대 체인을 교차 점검하여 정상(`PASS`), 주의(`WARNING`), 위험(`CRITICAL`) 등급을 산출한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP 및 Kubernetes API 호출을 우회하고 내장된 4대 결함 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리포트 자동 생성
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 결과 하단에 Google Cloud 콘솔 조치 URL(Bare URL 표준), `BackendConfig` 복구 YAML, 방화벽 생성 명령어를 출력하고 복습용 리포트(`report.md`)를 자동 생성 및 갱신한다.

### FR-05: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-05`
- **구현 상세**: GKE 클러스터 및 방화벽 규칙 등 인프라 자원 생성 시 `managed-by=google-cloud-0-to-1`, `scenario=gke-ingress-502-resolver`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 GCP 프로젝트 ID | 미지정 시 `gcloud config get-value project` 자동 감지 |
| `LOCATION` | GKE 클러스터 리전 또는 존 | `asia-northeast3` |
| `CLUSTER_NAME` | 진단 대상 GKE 클러스터명 | 미지정 시 리전 내 클러스터 자동 탐지 |
| `NAMESPACE` | 점검 대상 Kubernetes 네임스페이스 | `default` |
| `INGRESS_NAME` | 특정 Ingress 또는 Gateway 이름 필터 | `""` (네임스페이스 전체 점검) |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

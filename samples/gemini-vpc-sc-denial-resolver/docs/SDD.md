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

# 시스템 설계서 (SDD): Gemini VPC Service Controls 차단 감사 추적 및 처방 (`gemini-vpc-sc-denial-resolver`)

본 문서는 `gemini-vpc-sc-denial-resolver`의 4계층 시스템 런타임 토폴로지, 종단간 제어 시퀀스, 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

온프레미스 워크스테이션 및 VPC 내부 워크로드의 Gemini API 호출이 VPC Service Controls 보안 경계에서 차단될 때 Cloud Logging 정책 감사 로그를 역추적하는 4계층 토폴로지다.

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Client Ingress (클라이언트 인그레스)"]
        OnPremWorkstation["온프레미스 개발자 워크스테이션"]
        VPCInstance["VPC 내부 워크로드 / GKE 클러스터"]
        SecOps["보안 관리자 / SecOps 엔지니어"]
    end

    subgraph Layer2["Layer 2: Security & Perimeter Boundary (보안 경계)"]
        ServicePerimeter["VPC-SC 보안 서비스 경계 (Service Perimeter)"]
        IngressPolicy["Ingress 정책 (IP 대역 / SA 기반 허용)"]
        BridgePolicy["Perimeter Bridge (프로젝트 간 경계 브리지)"]
        PGA_PSC["Private Google Access 및 Private Service Connect"]
    end

    subgraph Layer3["Layer 3: Diagnostic & Logging Runtime (감사 분석 엔진)"]
        PolicyAuditLogs["Cloud Logging (cloudaudit.googleapis.com/policy)"]
        DiagnosticCLI["diagnose.py 정책 감사 역추적기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & Protected Services (보호 대상 리소스)"]
        VertexAIEndpoint["Vertex AI GenAI API (aiplatform.googleapis.com)"]
        ProtectedDatasets["BigQuery 및 Cloud Storage 자산"]
    end

    OnPremWorkstation -->|Gemini 호출 시도| ServicePerimeter
    VPCInstance -->|내부망 호출 시도| PGA_PSC
    PGA_PSC --> ServicePerimeter
    ServicePerimeter -.->|정책 불일치 시 차단 및 이벤트 기록| PolicyAuditLogs
    ServicePerimeter -->|수신 규칙 일치 시 통과| IngressPolicy
    IngressPolicy --> VertexAIEndpoint
    BridgePolicy --> ProtectedDatasets
    SecOps --> DiagnosticCLI
    DiagnosticCLI -->|정책 위반 UUID 조회| PolicyAuditLogs
    DiagnosticCLI --> ReportOutput
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

VPC Service Controls 경계에서 차단된 Gemini API 호출 건을 Cloud Logging 보안 정책 감사 로그(`cloudaudit.googleapis.com/policy`)에서 고유 거부 ID(UUID) 기반으로 역추적하고, 거부 사유 코드별 Ingress 규칙 및 복구 처방을 제시한다.

```mermaid
sequenceDiagram
    actor SecOps as 보안 관리자 / 인프라 엔지니어
    participant Client as 온프레미스 / VPC 클라이언트
    participant VPC_SC as VPC Service Controls 보안 경계
    participant Logging as Cloud Logging (cloudaudit.googleapis.com/policy)
    participant CLI as 진단 CLI (diagnose.py)
    participant Report as 진단 리포트 생성기 (report.md)

    Client->>VPC_SC: generate_content(model="gemini-4-hydrogen")

    rect rgb(255, 240, 240)
    note right of VPC_SC: 1단계: 보안 경계 차단 및 감사 이벤트 발행
    VPC_SC->>VPC_SC: Ingress 정책 및 호출자 IP/SA 대조 (불일치 감지)
    VPC_SC-->>Client: 403 PERMISSION_DENIED (VPC-SC 경계 차단)
    VPC_SC->>Logging: cloudaudit.googleapis.com/policy 기록 (UUID, denialReason)
    end

    rect rgb(240, 245, 255)
    note right of CLI: 2단계: 감사 로그 역추적 및 위반 원인 분석
    SecOps->>CLI: python diagnose.py --dry-run
    CLI->>Logging: entries.list(filter='logName="cloudaudit.googleapis.com/policy"')
    Logging-->>CLI: LogEntries(고유 거부 UUID, 호출 주체, 대상 메서드, 사유 코드)
    CLI->>CLI: 거부 사유 분석 (NO_MATCHING_INGRESS_POLICY 등)
    end

    rect rgb(245, 255, 245)
    note right of Report: 3단계: 맞춤 Ingress 규칙 처방 및 리포트 자동 생성
    CLI->>Report: generate_markdown_report(DenialEvents)
    Report->>Report: gcloud access-context-manager 수신 규칙 명령어 조립
    Report-->>SecOps: 거부 사례 상세 표, 복구 CLI 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- VPC Service Controls 차단 시 클라이언트에 반환되는 `403 PERMISSION_DENIED` 메시지만으로는 IP 대역 불일치, 서비스 계정 누락, 경계 간 브리지 미설정 등 근본 원인을 구분하기 어렵다.
- 본 도구는 Cloud Logging의 정책 감사 로그(`cloudaudit.googleapis.com/policy`)에서 고유 거부 ID(UUID)와 거부 사유 코드(`NO_MATCHING_INGRESS_POLICY` 등)를 추출하여 보안팀에 제출할 정확한 수신 허용 규칙(Ingress Rules) 명세를 즉시 산출한다.

### 보안 경계 및 복원력 설계
- **읽기 전용 감사 경계**: `roles/logging.viewer` 및 선택적 `roles/iam.securityViewer` 권한으로 감사 로그만 읽기 전용 조회하며, VPC Service Controls 보안 경계를 임의로 변경하지 않는다.
- **비대화형 및 가상 실행 복원력**: `sys.stdin.isatty()` 검증으로 자동화 환경 입력 대기를 방지하며, `--dry-run` 모드에서 외부 Cloud Logging 호출 없이 모의 차단 사례와 처방을 즉시 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 권한(`roles/iam.securityViewer`, `roles/logging.viewer`)만을 요구하며, 불필요한 쓰기 권한을 강제하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: `report.md` 저장 시 스크립트 실행 작업 디렉터리(`cwd`)와 무관하게 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 파일 유실을 방지한다.

### 거버넌스 및 모델 리전 정책
- **4대 필수 표준 라벨**: 연관 클라우드 인프라 자원 배포 시 `managed-by=google-cloud-0-to-1`, `scenario=gemini-vpc-sc-denial-resolver`, `env=sample`, `created-by=customer-engineer` 라벨을 주입한다.
- **기본 모델 및 리전**: 진단 대상 Vertex AI Gemini 기본 모델은 `gemini-4-hydrogen`, 호출 리전은 `global`, 일반 인프라 리전은 `asia-northeast3`을 기준으로 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 감사 조회 범위 확정) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (VPC-SC 정책 감사 로그 역추적 및 사유 판정) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`fetch_vpc_sc_denials`, `parse_denial_reason`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`print_mock_results`, `--dry-run`) |
| **BR-04** (수신 허용 규칙 처방 및 표준 리포트 생성) | **FR-04** (직관적 콘솔 조치 가이드 및 리포트 자동 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 감사 조회 범위 확정) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (VPC-SC 정책 감사 로그 역추적 및 사유 판정) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |
| **BR-04** (수신 허용 규칙 처방 및 표준 리포트 생성) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--config`, `--days`, `--dry-run`, `--limit`, `--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트 및 조회 범위를 자동 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: Cloud Logging 정책 감사 로그(`cloudaudit.googleapis.com/policy`)에서 거부 UUID, 호출 주체, 대상 서비스, 거부 사유 코드를 추출하여 원인을 판정한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 Cloud Logging API 호출을 우회하고 내장된 모의 거부 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리포트 자동 생성
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 결과 하단에 VPC Service Controls 문제 해결사 콘솔 URL(Bare URL 표준)과 수신 규칙 복구 명령어를 출력하고 복습용 리포트(`report.md`)를 자동 생성 및 갱신한다.

### FR-05: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-05`
- **구현 상세**: 연관 클라우드 인프라 자원 배포 시 `managed-by=google-cloud-0-to-1`, `scenario=gemini-vpc-sc-denial-resolver`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 감사 로그 조회 대상 GCP 프로젝트 ID | 미지정 시 `gcloud config get-value project` 자동 감지 |
| `DAYS` | Cloud Logging 조회 최근 기간 (일) | `7` |
| `LIMIT_COUNT` | 역추적할 실패 로그 최대 출력 건수 | `5` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

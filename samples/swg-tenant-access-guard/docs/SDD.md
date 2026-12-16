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

# 시스템 설계서 (SDD): 사내 관문 SWG 헤더 주입 및 Context-Aware Access 단말기 인가 진단 (swg-tenant-access-guard)

본 문서는 `swg-tenant-access-guard` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 사내 관문 프록시 및 단말기 인가 보안 경계 설계 원리, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~`FR-06`) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: Enterprise Client & Ingress (사내 단말기 및 트래픽 유입)"]
        direction TB
        CorpDevice["사내 인가 업무용 단말기<br/>(Chrome Enterprise Core / Endpoint)"]
        ClientTraffic["콘솔 및 AI 웹 트래픽<br/>(*.google.com, *.googleapis.com)"]
        CorpDevice --> ClientTraffic
    end

    subgraph Layer2["Layer 2: SWG Gateway & Header Injection (사내 관문 보안 경계)"]
        direction TB
        SWGProxy["사내 관문 프록시 (SWG)<br/>(Squid / Envoy / Zscaler)"]
        DomainHeader["개인 계정 차단 헤더<br/>(X-GoogApps-Allowed-Domains)"]
        TenantHeader["테넌트 우회 차단 헤더<br/>(X-Goog-Allowed-Resources)"]
        SWGProxy --- DomainHeader
        SWGProxy --- TenantHeader
    end

    subgraph Layer3["Layer 3: Policy Enforcement & Diagnostic Runtime (인가 평가 및 진단)"]
        direction TB
        GoogleIdentity["Google Cloud Identity & Access Management"]
        CAAPolicy["Context-Aware Access (CAA)<br/>(Access Context Manager 단말기 정책)"]
        GuardEngine["swg-tenant-access-guard<br/>(diagnose.py)"]
        GoogleIdentity --> CAAPolicy
        CAAPolicy --> GuardEngine
    end

    subgraph Layer4["Layer 4: Target Backend & Enterprise SaaS (보호 대상 클라우드 자산)"]
        direction TB
        GCPConsole["Google Cloud 콘솔 및 API"]
        GeminiEnterpriseApp["Gemini Enterprise 웹 대화형 앱"]
        EnterpriseData["사내 BigQuery / Cloud Storage"]
    end

    ClientTraffic ==>|"포트 443 경유"| SWGProxy
    SWGProxy ==>|"헤더 주입 후 아웃바운드"| GoogleIdentity
    CAAPolicy -->|인가 승인 시| GCPConsole
    CAAPolicy -->|인가 승인 시| GeminiEnterpriseApp
    GeminiEnterpriseApp --> EnterpriseData
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor SecAdmin as 보안 관리자 / CISO
    participant CLI as CLI 컨트롤러 (diagnose.py)
    participant SWG as 사내 관문 프록시 (SWG)
    participant ACMAPI as Access Context Manager API
    participant OrgAPI as Cloud Resource Manager API
    participant FileSys as 로컬 파일 시스템 (report.md)

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: SWG 헤더 및 CAA 단말기 정책 실사
    SecAdmin->>CLI: python diagnose.py --org-id $ORG_ID --domain example-corp.com
    CLI->>SWG: HTTP CONNECT / GET 프로브 (헤더 주입 검사)
    SWG-->>CLI: 아웃바운드 요청 헤더 응답 (X-GoogApps, X-Goog-Allowed-Resources)
    CLI->>ACMAPI: gcloud access-context-manager levels list --policy $POLICY_ID
    ACMAPI-->>CLI: 인가 단말기(OS, 디바이스 정책) 접근 수준 반환
    CLI->>OrgAPI: gcloud organizations get-iam-policy $ORG_ID
    OrgAPI-->>CLI: 조건부 IAM 바인딩 및 CAA 정책 적용 상태 반환
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 통제 정합성 판정 및 처방 도출
    CLI->>CLI: 4대 핵심 통제 항목(도메인 제한, 테넌트 제한, 단말기 정책, 그룹 바인딩) 종합 판정
    CLI->>CLI: Squid/Envoy 프록시 설정 스니펫 및 gcloud 복구 명령 합성
    CLI->>FileSys: save_markdown_report(report.md)
    FileSys-->>CLI: 덮어쓰기 완료
    CLI-->>SecAdmin: 항목별 결과 브리핑 및 금융보안원 보안대책 소명 가이드 출력
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- **이중 테넌트 차단(SWG)과 단말기 인가(CAA) 결합**: 금융보안원 생성형 AI 보안대책 이행서 3.2 항목(인가된 관리자 단말기 접속 통제)을 충족하기 위해 (1) 사내 관문 프록시(SWG)의 `X-GoogApps-Allowed-Domains` 개인 계정 차단 헤더, (2) `X-Goog-Allowed-Resources`(base64url 인코딩된 조직 리소스 strict 제한) 외부 GCP 테넌트 우회 차단 헤더, (3) Access Context Manager 기반 Context-Aware Access(CAA) 회사 지급 단말기 정책 및 보안 그룹 바인딩을 교차 검증한다.
- **최소 읽기 권한 경계**: 진단 스크립트는 `roles/accesscontextmanager.policyReader` 및 `roles/resourcemanager.organizationViewer` 조회 권한만으로 정책 정합성을 감사하며, 프록시 헤더 주입 및 Access Level 생성은 네트워크, 보안 관리자가 출력된 스니펫을 검토 후 반영한다.
- **가상 실행 및 비대화형 복원력**: `--dry-run` 모드에서 SWG 프록시 네트워크 연결 없이 4대 통제 항목 시뮬레이션과 base64url 인코딩 헤더 권장값을 즉시 도출하며, `sys.stdin.isatty()` 검증으로 CI/CD 자동화 호환성을 보장한다.

### 권장 SWG HTTP 헤더 주입 규격
```http
X-GoogApps-Allowed-Domains: example-corp.com
X-Goog-Allowed-Resources: eyJyZXNvdXJjZXMiOlsib3JnYW5pemF0aW9ucy8xMjM0NTY3ODkwMTIiXSwib3B0aW9ucyI6InN0cmljdCJ9
```
*(JSON 원문 `{"resources":["organizations/123456789012"],"options":"strict"}`의 base64url 인코딩 문자열)*

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

### 비기능적 기술 요구 사항 (NFR)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 읽기 권한(`roles/accesscontextmanager.policyReader`, `roles/resourcemanager.organizationViewer`)만을 요구하며, 불필요한 쓰기 권한을 강제하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 문서 내에 실제 조직 ID, 사내 도메인, 개인 식별 정보(PII)를 하드코딩하지 않으며(`example-corp.com`, `123456789012` 가명 사용), Bare URL `( https://... )` 원칙을 준수한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다.

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: Access Context Manager 연계 인프라 및 보안 로그 자원 프로비저닝 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=swg-tenant-access-guard`
  - `env=sample`
  - `created-by=customer-engineer`
- **기본 리전 정책**: Access Context Manager는 글로벌 조직 수준 정책으로 적용되며, 연계 감사 로그 싱크 및 인프라 리소스는 대한민국 서울 리전(`asia-northeast3`) 배포를 권장한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 조직/프록시 정보 자동 탐지) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`parse_arguments`) |
| **BR-02** (SWG 2대 헤더 및 Context-Aware Access 단말기 정책 진단) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`diagnose_swg_headers`, `diagnose_context_aware_access`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_data`) |
| **BR-04** (base64url 헤더 권장값, ACM 복구 명령 및 콘솔 가이드) | **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리 안내) | `diagnose.py` (`print_terminal_report`, `build_markdown_report`) |
| **BR-05** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | **FR-05** (마크다운 진단 리포트 자동 생성 및 덮어쓰기) | `diagnose.py` (`save_markdown_report`), `report.md` |
| **BR-06** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-06** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 조직/프록시 정보 자동 탐지) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (SWG 2대 헤더 및 Context-Aware Access 단말기 정책 진단) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-02** (비대화형 환경 호환성) |
| **BR-04** (base64url 헤더 권장값, ACM 복구 명령 및 콘솔 가이드) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |
| **BR-05** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-06** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--config`, `--domain`, `--dry-run`, `--group-email`, `--json`, `--org-id`, `--project`, `--proxy-url`) > `.env` > `gcloud config` 활성 설정 순으로 대상 조직 및 프록시 정보를 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: SWG의 `X-GoogApps-Allowed-Domains`, `X-Goog-Allowed-Resources` 헤더 주입 상태와 Access Context Manager 단말기 접근 레벨 및 보안 그룹 바인딩을 점검해 `PASS`, `WARNING`, `FAIL`을 판정한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 네트워크 및 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리소스 정리 안내
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 결과 하단에 Google Cloud 콘솔 조치 URL(Bare URL 표준), base64url 인코딩 헤더 권장값 및 Access Context Manager 복구 명령어를 출력한다.

### FR-05: 마크다운 진단 리포트 (`report.md`) 자동 생성 및 덮어쓰기
- **연관 BR**: `BR-05`
- **구현 상세**: 진단 실행 시 터미널 출력과 동일한 항목별 진단 결과 및 설정 가이드를 담은 `report.md` 파일을 스크립트 디렉터리 절대 경로에 자동 기록 및 갱신한다.

### FR-06: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-06`
- **구현 상세**: Access Context Manager 연계 인프라 프로비저닝 시 `managed-by=google-cloud-0-to-1`, `scenario=swg-tenant-access-guard`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `TARGET_ORG_ID` | 테넌트 제한 및 CAA 정책 점검 대상 Google Cloud 조직 ID | 미지정 시 `gcloud organizations list` 활성 조직 자동 감지 |
| `ALLOWED_DOMAIN` | `X-GoogApps-Allowed-Domains` 검증 대상 사내 허용 도메인 | `example-corp.com` |
| `AUTHORIZED_GROUP_EMAIL` | CAA 단말기 정책이 바인딩된 인가 관리자 보안 그룹 이메일 | `gcp-authorized-users@example-corp.com` |
| `SWG_PROXY_URL` | 아웃바운드 HTTP 헤더 주입 검증 대상 사내 SWG 프록시 URL | `https://swg-proxy.internal.example-corp.com:8080` |
| `PROJECT_ID` | 보조 컨텍스트 조회용 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값`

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

# 시스템 설계서 (SDD): Gemini Enterprise 도입을 위한 도메인 충돌(`domain_in_use`) 진단기

본 문서는 Gemini Enterprise 도입 시 비관리(Unmanaged) 계정으로 인해 발생하는 사내 도메인 선점 충돌(`domain_in_use`)을 진단하고 Cloud Identity Free 기반 테넌트 인수 및 안착 절차를 처방하는 시스템 아키텍처, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 규약을 정의한다. 비즈니스 배경은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["1. 사용자 인터랙션 계층 (User Interaction)"]
        Admin["사내 IT 어드민 / 도메인 관리자"] -->|"1. 도메인 충돌 진단 실행"| CLI["진단 컨트롤러<br/>(diagnose.py)"]
    end

    subgraph Layer2["2. 보안 및 신원 검증 경계 (Security & Identity Boundary)"]
        TXTCheck{"DNS TXT 소유권 토큰<br/>(google-site-verification)"}
        AdminAuth["Google Workspace / Cloud Identity<br/>슈퍼 관리자 인가 자격 증명"]
    end

    subgraph Layer3["3. 진단 런타임 계층 (Diagnostic Runtime & Resolution)"]
        Engine["도메인 충돌 진단 엔진<br/>(domain_in_use 역추적)"]
        TakeoverGen["미관리 사용자 인수 스크립트 생성기<br/>(Cloud Identity Free 프로비저닝)"]
        Engine --> TakeoverGen
    end

    subgraph Layer4["4. 대상 백엔드 서비스 계층 (Target Backend Services)"]
        DNS["사내 외부 DNS 서버<br/>(Route53 / Cloudflare / 온프레미스 DNS)"]
        AdminAPI["Google Admin Console & Directory API<br/>(계정 통합 및 라이선스 관리)"]
        IdentityTenant["Cloud Identity 테넌트<br/>(50+ 무료 계정 풀)"]
        GEApp["Gemini Enterprise app<br/>(엔터프라이즈 인스턴스)"]
    end

    CLI -->|"2. DNS TXT 질의"| TXTCheck
    TXTCheck -->|"레코드 확인"| DNS
    CLI -->|"3. 도메인 상태 실사"| AdminAuth
    AdminAuth -->|"디렉터리 조회"| AdminAPI
    TakeoverGen -->|"4. 테넌트 소유권 전환"| IdentityTenant
    IdentityTenant -->|"5. 안전한 라이선스 할당"| GEApp

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class Admin,CLI portal;
    class TXTCheck,AdminAuth security;
    class Engine,TakeoverGen runtime;
    class DNS,AdminAPI,IdentityTenant,GEApp backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Admin as 사내 IT 어드민 / 도메인 관리자
    participant CLI as 진단 CLI (diagnose.py)
    participant DNS as 사내 외부 DNS (TXT 질의)
    participant AdminAPI as Google Admin Console API
    participant Identity as Cloud Identity 테넌트

    Admin->>CLI: python diagnose.py --domain example-corp.com

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: DNS TXT 소유권 검증 토큰 감사
    CLI->>DNS: dig TXT example-corp.com (또는 socket/dns lookup)
    DNS-->>CLI: DNS TXT 레코드 반환 (google-site-verification 확인)
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 도메인 선점 충돌 및 미관리 사용자(Unmanaged Users) 진단
    CLI->>AdminAPI: checkDomainInUse(example-corp.com)
    AdminAPI-->>CLI: domain_in_use 충돌 여부 및 미관리 계정 현황 반환
    end

    rect rgb(255, 245, 240)
    note right of CLI: 3단계: Cloud Identity Free 프로비저닝 및 소유권 인수 명령 합성
    CLI->>Identity: build_takeover_plan(domain, verification_token)
    Identity-->>CLI: 50+ 무료 라이선스 배포 및 계정 전환 가이드 도출
    end

    CLI-->>Admin: 도메인 충돌 해결 처방 리포트 및 report.md 생성
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

- **핵심 설계 원리 (Core Design Rationale)**: Gemini Enterprise는 Google Workspace와 별개의 독립 제품이므로 유료 Workspace 라이선스 없이 `Cloud Identity Free`만으로 전사 테넌트를 배포할 수 있다. 그러나 임직원이 과거 회사 도메인 이메일로 무료 서비스에 개별 가입한 경우 비관리(Unmanaged) 테넌트가 도메인을 선점하여 `domain_in_use` 충돌이 발생한다. 본 도구는 외부 DNS TXT 레코드(`google-site-verification`) 존재 여부와 도메인 점유 상태를 진단하고, 소유권 인수(Takeover), 미관리 계정 통합 또는 임시 계정(`gtempaccount.com`) 분리, Cloud Identity Free 활성화 절차를 단계별로 처방한다.
- **보안 및 최소 권한 경계**: 진단 CLI는 DNS TXT 조회와 읽기 전용 확인(`roles/viewer`)만 수행한다. DNS TXT 레코드 추가는 사내 DNS 관리자가, 도메인 소유권 인수와 미관리 사용자 초대는 Google Admin Console 슈퍼 관리자가 승인 후 실행하도록 권한 경계를 분리한다.
- **복원력 및 폴백 설계**: `--dry-run` 모드에서 외부 DNS/Admin API 호출 없이 `example.com` 모의 충돌 데이터(미관리 계정 8명)로 1초 이내에 진단을 검증한다. 비대화형 환경(`not sys.stdin.isatty()`)에서도 입력 대기 없이 기본 도메인(`example.com`)으로 안전하게 종료한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 권한(`roles/viewer`)만을 요구하며 실제 도메인 인수나 외부 DNS 변경을 자동 집행하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기 없이 안전하게 기본 도메인(`example.com`)을 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 기본 리포트 내에 실제 기업 도메인이나 개인 식별 정보(PII)를 하드코딩하지 않고 `example.com`, `sample-project-id` 가명만 사용하며, 모든 외부 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-04 (기본 리전 규약 준수)**: 연계된 일반 클라우드 인프라 리소스 구성 시 대한민국 서울 리전(`asia-northeast3`) 기본 리전 표준을 준수한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 점검 도메인 자동 탐지) | **FR-01** (계층형 설정 및 도메인, 프로젝트 파싱) | `diagnose.py` |
| **BR-02** (DNS TXT 검증 및 `domain_in_use` 충돌 진단) | **FR-02** (DNS TXT 조회 및 선점 충돌 판정) | `diagnose.py` |
| **BR-03** (Cloud Identity Free 테넌트 인수 가이드) | **FR-03** (소유권 인수 및 계정 통합 콘솔 가이드) | `diagnose.py` |
| **BR-04** (가상 실행 기반 무과금 사전 검증) | **FR-04** (`--dry-run` 시뮬레이션 스모크 모드) | `diagnose.py` |
| **BR-05** (마크다운 진단 리포트 자동 생성) | **FR-05** (`report.md` 렌더링 및 덮어쓰기) | `diagnose.py`, `report.md` |
| **BR-06** (연계 클라우드 리소스 4대 표준 라벨링 준수) | **FR-06** (연계 리소스 가이드 4대 표준 라벨 주입) | `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 점검 도메인 자동 탐지) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (DNS TXT 검증 및 `domain_in_use` 충돌 진단) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (Cloud Identity Free 테넌트 인수 가이드) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-04** (가상 실행 기반 무과금 사전 검증) | **NFR-03** (민감 정보 비식별화) |
| **BR-05** (마크다운 진단 리포트 자동 생성) | **NFR-03** (민감 정보 비식별화) |
| **BR-06** (연계 클라우드 리소스 4대 표준 라벨링 준수) | **NFR-04** (기본 리전 규약 준수) |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

### FR-01: 계층형 환경 설정 및 점검 도메인, 프로젝트 파싱
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`-d`/`--domain`, `-p`/`--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 대상 도메인과 프로젝트를 확정한다.

### FR-02: DNS TXT 레코드 검증 및 `domain_in_use` 충돌 판정
- **연관 BR**: `BR-02`
- **구현 상세**: 외부 DNS TXT 레코드(`google-site-verification`) 존재 여부와 `domain_in_use` 비관리 계정 선점 상태를 분석하여 `VERIFIED`/`NOT VERIFIED` 및 조치 필요 등급을 산출한다.

### FR-03: Cloud Identity Free 테넌트 인수 및 계정 통합 가이드 생성
- **연관 BR**: `BR-03`
- **구현 상세**: 유료 Google Workspace 없이 Cloud Identity Free로 도메인 소유권을 인수하고 미관리 계정을 통합 또는 분리(`gtempaccount.com`)하는 단계별 Google Admin Console Bare URL과 절차를 출력한다.

### FR-04: 가상 실행(`--dry-run`) 시뮬레이션 스모크 모드
- **연관 BR**: `BR-04`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 DNS 및 Admin API 호출을 우회하고 내장된 `example.com` 충돌 시뮬레이션 데이터(미관리 계정 8명)로 1초 내에 진단을 검증한다.

### FR-05: 마크다운 진단 리포트(`report.md`) 자동 생성
- **연관 BR**: `BR-05`
- **구현 상세**: 도메인 충돌 판정 결과, DNS TXT 검증 상태 및 단계별 인수 체크리스트를 표준 마크다운 형식의 `report.md`로 자동 저장 및 덮어쓴다.

### FR-06: 연계 클라우드 리소스 4대 표준 라벨 주입
- **연관 BR**: `BR-06`
- **구현 상세**: 연계된 GCP 프로젝트 및 테넌트 인프라 생성 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-domain-resolver`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `-p`/`--project` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `TARGET_DOMAIN` | 점검 대상 기업 도메인명 | `-d`/`--domain` > `.env` > 기본값 `example.com` |
| `DNS_HOST` | DNS TXT 레코드 검증 대상 호스트 접두사 | `.env` > 기본값 `@` (루트 도메인) |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

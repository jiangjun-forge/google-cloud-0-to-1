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

# 시스템 설계서 (SDD): Gemini Enterprise 사내망 방화벽 FQDN 연결 진단기 (gemini-enterprise-fqdn-checker)

본 문서는 `gemini-enterprise-fqdn-checker`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 네트워크 보안 경계 및 환경 변수 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User Interaction"]
        User["사내 임직원 업무 단말기"] -->|"웹 포털 접속 (HTTPS 443)"| GEApp["Gemini Enterprise app"]
        NetAdmin["네트워크 / 보안 관리자"] -->|"1. FQDN 사전 프로브 실행"| CLI["진단 컨트롤러<br/>(diagnose.py)"]
    end

    subgraph Layer2["Layer 2: Security & Network Boundary"]
        DNSResolver["사내 내부 DNS 서버<br/>(조건부 전달자 / PSC 해석)"]
        Firewall["사내 차세대 방화벽 / 관문 프록시<br/>(SWG / NGFW 아웃바운드 443 정책)"]
    end

    subgraph Layer3["Layer 3: Hosting Runtime & Probe Engine"]
        Engine["병렬 소켓 및 TLS 프로브 엔진<br/>(DNS 해석 + TCP 443 핸드셰이크 계측)"]
        Classifier["차단 FQDN 중요도 분류기<br/>(Core API, Auth, Static Assets, User Content)"]
        Engine --> Classifier
    end

    subgraph Layer4["Layer 4: Target Backend & Google Core Services"]
        CoreAPI["Discovery Engine & Vertex AI 코어 API<br/>(discoveryengine.clients6.google.com 등)"]
        AuthSvc["Google 계정 인증 서비스<br/>(accounts.google.com, auth.cloud.google.com)"]
        StaticAssets["UI 및 정적 미디어 CDN<br/>(fonts.gstatic.com, www.gstatic.com)"]
    end

    CLI -->|"2. 병렬 프로브 인입"| Layer2
    DNSResolver -->|"DNS 질의 해석"| Engine
    Firewall -->|"TCP 443 검사"| Engine
    Engine -->|"3. 코어 API 검증"| CoreAPI
    Engine -->|"3. 인증 엔드포인트 검증"| AuthSvc
    Engine -->|"3. 정적 에셋 검증"| StaticAssets
    Classifier -->|"4. 방화벽 허용 명세 합성"| NetAdmin

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class User,GEApp,NetAdmin,CLI portal;
    class DNSResolver,Firewall security;
    class Engine,Classifier runtime;
    class CoreAPI,AuthSvc,StaticAssets backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor NetAdmin as 네트워크 / 보안 엔지니어
    participant CLI as 진단 CLI (diagnose.py)
    participant DNS as 사내 내부 DNS 서버
    participant FW as 사내 관문 방화벽 / SWG 프록시
    participant Google as Google Core 엔드포인트

    NetAdmin->>CLI: python diagnose.py --timeout 2.0

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: Exact 필수 FQDN 병렬 DNS 해석
    par 각 FQDN 순회 (ThreadPool)
        CLI->>DNS: getaddrinfo(fqdn, 443)
        DNS-->>CLI: 해석된 IP 목록 반환 (또는 DNS NXDOMAIN/TIMEOUT)
    end
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: TCP 443 소켓 연결 및 TLS 핸드셰이크
    par 성공한 DNS 대상 순회
        CLI->>FW: connect(IP, 443, timeout=2.0)
        FW->>Google: TCP SYN 패킷 포워딩
        alt 연결 허용 (Pass)
            Google-->>CLI: SYN-ACK 및 TLS 핸드셰이크 완료
        else 방화벽 차단/타임아웃 (Fail)
            FW-->>CLI: RST 반환 또는 타임아웃 발생
        end
    end
    end

    rect rgb(255, 245, 240)
    note right of CLI: 3단계: 중요도별 분류 및 방화벽 오픈 가이드 합성
    CLI->>CLI: Core API, Auth, Static 자산별 연결성 매트릭스 집계
    CLI->>CLI: 차단된 FQDN에 대한 방화벽 허용 규칙 및 SWG 명세 도출
    end

    CLI-->>NetAdmin: 종합 연결성 표 및 report.md 생성
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **와일드카드 배제 Exact FQDN 목록화**: 사내망 보안 규정상 `*.googleapis.com`, `*.gstatic.com` 같은 와일드카드 등록이 금지된 환경에서도 바로 적용할 수 있도록 Core API, Auth & Session, Static Assets, User Content 4대 범주의 정확한 FQDN만 병렬 검증한다.
- **2단계 분리 프로브(DNS + TLS/443)**: DNS 해석 실패(`NXDOMAIN`)와 방화벽 포트 차단(`TCP 443 RST/Timeout`)을 분리 계측하여 내부 DNS 전달자 장애와 SWG/방화벽 정책 누락을 명확히 구분한다.

### 보안 경계 및 최소 권한 설계
- **무권한(Zero IAM) 읽기 전용 프로브**: 순수 표준 소켓 및 TLS 핸드셰이크만 수행하므로 진단 단계에서 GCP IAM 권한이나 인증 자격 증명이 불필요하며 클라우드 리소스를 변경하지 않는다.
- **후속 방화벽 적용 권한 분리**: 실제 Cloud Next Generation Firewall 규칙을 생성할 때만 네트워크 관리자가 `roles/compute.securityAdmin` 권한으로 제안 명령을 검토 후 실행한다.

### 회복 탄력성 및 가상 실행 설계
- **소켓 타임아웃 방어**: 개별 FQDN 프로브에 기본 2.0초(`--timeout`) 제한을 두어 폐쇄망 방화벽의 패킷 드롭(Silent Drop) 환경에서도 프로세스 멈춤 없이 전체 목록을 1분 이내에 완결한다.
- **결정론적 가상 실행 (`--dry-run`)**: 외부 통신 없이 모의 방화벽 차단 시나리오를 시뮬레이션하여 리포트 출력과 JSON 포맷을 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (무권한(Zero IAM) 로컬 실행 및 최소 권한 분리)**: 로컬 FQDN 진단은 GCP IAM 권한 없이 읽기 전용으로 동작하며, 후속 방화벽 규칙 적용 시에만 `roles/compute.securityAdmin` 최소 권한을 요구한다.
- **NFR-02 (비대화형 환경 호환성 및 타임아웃 방어)**: `sys.stdin.isatty()` 검증과 기본 2.0초 소켓 타임아웃 제한으로 폐쇄망 패킷 드롭 및 CI/CD 환경에서 멈춤(Hang) 없이 동작한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 실제 사내 프로젝트 ID나 내부 IP를 하드코딩하지 않고 `sample-project-id` 가명만 사용하며, 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-04 (기본 리전 규약 준수)**: 후속 VPC 방화벽 및 네트워크 리소스 구성 시 대한민국 서울 리전(`asia-northeast3`) 기본 리전 표준을 준수한다.

### 4대 표준 라벨링 및 기본 리전 정책
- **필수 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-fqdn-checker`, `env=sample`, `created-by=customer-engineer`
- **일반 인프라 기본 리전**: 후속 VPC 방화벽 및 네트워크 리소스 구성 시 기본 리전은 `asia-northeast3`를 권장한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 설정 및 카테고리, 타임아웃 필터) | **FR-01** (계층형 설정 및 카테고리, 타임아웃 파싱) | `diagnose.py` |
| **BR-02** (Exact FQDN 병렬 DNS 및 TCP 443 진단) | **FR-02** (병렬 DNS 해석 및 TCP 443 TLS 프로브) | `diagnose.py` |
| **BR-03** (가상 실행 기반 무통신 사전 검증) | **FR-03** (`--dry-run` 모의 차단 시뮬레이션 모드) | `diagnose.py` |
| **BR-04** (자동화 파이프라인용 JSON 출력) | **FR-04** (`--json` 구조화 표준 출력) | `diagnose.py` |
| **BR-05** (방화벽 허용 명세 및 `report.md` 생성) | **FR-05** (SWG/NGFW 허용 명세 및 `report.md` 저장) | `diagnose.py`, `report.md` |
| **BR-06** (방화벽 정책 4대 표준 라벨링 준수) | **FR-06** (방화벽 CLI 4대 표준 라벨 주입) | `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 설정 및 카테고리, 타임아웃 필터) | **NFR-02** (비대화형 호환성 및 타임아웃 방어) |
| **BR-02** (Exact FQDN 병렬 DNS 및 TCP 443 진단) | **NFR-01** (무권한 로컬 실행 및 권한 분리) |
| **BR-03** (가상 실행 기반 무통신 사전 검증) | **NFR-03** (민감 정보 비식별화) |
| **BR-04** (자동화 파이프라인용 JSON 출력) | **NFR-02** (비대화형 환경 호환성) |
| **BR-05** (방화벽 허용 명세 및 `report.md` 생성) | **NFR-03** (민감 정보 비식별화) |
| **BR-06** (방화벽 정책 4대 표준 라벨링 준수) | **NFR-04** (기본 리전 규약 준수) |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

### FR-01: 계층형 환경 설정 및 카테고리, 타임아웃 파싱
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--category`, `--timeout`, `-p`/`--project`) > `.env`(`PROBE_TIMEOUT_SECONDS`) > `gcloud config` 활성 설정 순으로 필터와 타임아웃(기본 2.0초)을 확정한다.

### FR-02: Exact FQDN 병렬 DNS 해석 및 TCP 443 TLS 프로브
- **연관 BR**: `BR-02`
- **구현 상세**: Core API, Auth & Session, Static Assets, User Content 4대 범주의 정확한 FQDN에 대해 병렬 DNS 해석(`getaddrinfo`)과 TCP 443 TLS 핸드셰이크를 계측하여 `PASS`, `FAIL` 및 RTT를 판정한다.

### FR-03: 가상 실행(`--dry-run`) 모의 차단 시뮬레이션 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 소켓 통신을 우회하고 내장된 모의 방화벽 차단 시나리오로 1초 내에 전체 진단을 검증한다.

### FR-04: 자동화 파이프라인용 JSON 구조화 출력
- **연관 BR**: `BR-04`
- **구현 상세**: `--json` 플래그 지정 시 카테고리별 FQDN 연결성 결과 배열 및 RTT 통계를 유효한 UTF-8 JSON 문자열로 표준 출력한다.

### FR-05: SWG/NGFW 방화벽 허용 명세 및 `report.md` 생성
- **연관 BR**: `BR-05`
- **구현 상세**: 차단된 FQDN 목록, SWG 프록시 화이트리스트 및 Cloud Next Generation Firewall `gcloud` 허용 명령어를 터미널과 `report.md`에 저장한다.

### FR-06: 방화벽 CLI 4대 표준 라벨 주입
- **연관 BR**: `BR-06`
- **구현 상세**: 방화벽 정책 및 관련 네트워크 리소스 생성 명령에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-fqdn-checker`, `env=sample`, `created-by=customer-engineer`)을 필수로 반영한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `-p`/`--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `PROBE_TIMEOUT_SECONDS` | 개별 FQDN 연결 타임아웃 (초) | `--timeout` 미지정 시 참조, 최종 기본값 `2.0` |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

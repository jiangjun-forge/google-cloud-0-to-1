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

# 시스템 설계서 (SDD): Gemini Enterprise 실시간 데이터 커넥터 리졸버 (gemini-enterprise-factory-connector)

본 문서는 `gemini-enterprise-factory-connector`의 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 보안 경계 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, CLI 옵션 및 구현 명세는 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Client["Layer 1: User Interaction (Gemini Enterprise app)"]
        DataAdmin["데이터 관리자 / 엔지니어"] -->|"1. 사내 기간계 연결 요청"| GEApp["Gemini Enterprise app<br/>웹 대화형 포털 (/r/agents)"]
    end

    subgraph Security["Layer 2: Security & IAM Boundary"]
        ConnectorSA["대행 서비스 계정<br/>(ge-connector-sa)<br/>roles/discoveryengine.admin"]
        ACLBoundary["문서 레벨 ACL 격리<br/>(Cloud Identity 사용자 매핑)"]
    end

    subgraph Runtime["Layer 3: Hosting Runtime & Sandbox"]
        GEApp -->|"2. 실시간 커넥터 리졸버 세션 인입"| Engine["Agent Engine 런타임<br/>(ResilientAdkApp / Gemini Flash)"]
        WebSearch["Google Search Grounding<br/>(공식 커넥터 스키마 조회)"] --- Engine
        Tools["bind_enterprise_datastore_tool"] --> Engine
        ConnectorSA -.->|"최소 권한 위임"| Tools
    end

    subgraph Backend["Layer 4: Target Backend & Data"]
        Tools -->|"3. Data Store 프로비저닝 및 엔진 바인딩"| DiscEng["Discovery Engine Data Store<br/>(증분 색인 및 ACL 동기화)"]
        SaaSAssets["사내 기간계 SaaS<br/>(Jira, Confluence, Salesforce, OneDrive 등)"] -.->|"증분 색인 동기화"| DiscEng
        ACLBoundary -.->|"권한 필터링"| DiscEng
        DiscEng -->|"4. RAG 검색 색인 및 그라운딩"| GEApp
    end

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#fbbc04,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class DataAdmin,GEApp portal;
    class ConnectorSA,ACLBoundary security;
    class Engine,WebSearch,Tools runtime;
    class DiscEng,SaaSAssets backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Arch as 아키텍트 / 데이터 엔지니어
    participant Resolver as Live Connector Resolver (diagnose.py / Agent Engine)
    participant Web as Google Search Grounding (Gemini Flash)
    participant DiscEng as Discovery Engine REST API (대상 GCP 프로젝트)

    Arch->>Resolver: --connector "OneDrive" (또는 대화형 입력)
    Resolver->>Web: 공식 Google Cloud OneDrive 커넥터 튜토리얼 및 스키마 검색
    Web-->>Resolver: 인증 방식(Entra ID OAuth), 필수 파라미터, ACL 매핑 규칙 반환
    Resolver->>Arch: 필수 파라미터(Tenant ID, Client ID 등) 대화형 확인 및 수집
    Arch-->>Resolver: 파라미터 입력 및 실연동 승인 (--apply)

    rect rgb(240, 255, 245)
    note right of Resolver: 대상 GCP 프로젝트 Data Store 및 Connector 실연동
    Resolver->>DiscEng: POST /dataStores (DataStore 생성, 4대 표준 라벨 포함)
    DiscEng-->>Resolver: DataStore ID 반환
    Resolver->>DiscEng: POST /dataConnector (수집된 인증 파라미터 및 ACL 동기화 설정)
    DiscEng-->>Resolver: DataConnector 활성화 완료
    Resolver->>DiscEng: POST /engines/{ge_app_id}:bindDataStore (GE App 바인딩)
    DiscEng-->>Resolver: 200 OK (연동 완료)
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **Zero-Catalog 실시간 커넥터 스키마 탐색**: 정적 카탈로그 없이 사용자가 입력한 커넥터 명칭(`OneDrive`, `Notion`, `Jira` 등)을 기반으로 Gemini Flash와 Google Search Grounding으로 최신 공식 커넥터 스키마와 인증 파라미터를 실시간 파싱한다.
- **다중 인스턴스 충돌 방어**: 부서별 다중 인스턴스 연동을 허용하되 고유 타임스탬프 접미사를 부여하여 `DataStore ID` 충돌을 방지한다.

### 2-Tier 인증 분리 및 보안 경계 (2-Tier Auth Split)
- **Tier 1 (사용자 상호작용 및 명시적 승인)**: 기본 실행 시에는 실행 명세와 REST/CLI 명령만 안전하게 생성하며, `--apply` 플래그를 명시할 때만 실제 GCP API 변경을 집행한다.
- **Tier 2 (대행 서비스 계정 및 시크릿 격리)**: 실제 Data Store 생성과 엔진 바인딩은 대행 서비스 계정(`ge-connector-sa`)이 수행하며, 수집된 OAuth 시크릿과 토큰은 `report.md`나 로그에 평문 기록하지 않고 `<REDACTED_SECRET>`로 마스킹한다.
- **문서 레벨 ACL 동기화**: `PUBLIC`, `GROUP_RESTRICTED`, `USER_RESTRICTED` 3단계 접근 격리와 Cloud Identity 사용자 매핑을 `DataConnector` 페이로드에 강제한다.

### 회복 탄력성 및 가상 실행 설계
- **타임아웃 및 에어갭 폴백**: 외부 검색 및 API 호출에 2.0초~10.0초 타임아웃을 강제하며, 폐쇄망이나 오프라인 환경에서는 내장 폴백 명세를 즉시 반환한다.
- **결정론적 가상 실행 (`--dry-run`)**: 실제 GCP API 호출 없이 `sample-project-id` 가명으로 전체 매니페스트 합성을 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| NFR ID | 항목 | 기술 규격 및 검증 기준 |
| :--- | :--- | :--- |
| **NFR-01** | 순수 Python 단일 실행 | `python diagnose.py` 단일 명령으로 Linux, macOS, Windows에서 외부 쉘 래퍼 없이 동작한다. |
| **NFR-02** | 시크릿 및 PII 비노출 | 인증 시크릿과 민감 파라미터는 로그와 `report.md`에서 `<REDACTED_SECRET>`로 마스킹한다. |
| **NFR-03** | 결정론적 가상 실행 | `--dry-run` 모드에서 `sample-project-id` 가명을 사용하여 외부 API 호출 없이 파이프라인을 시뮬레이션한다. |
| **NFR-04** | 에어갭 무중단 보장 | 외부 검색 실패 시 2.0초~10.0초 타임아웃 방어 후 내장 폴백 명세를 반환한다. |
| **NFR-05** | 4대 표준 리소스 라벨링 | 생성되는 모든 Data Store 매니페스트 및 클라우드 리소스에 4대 표준 라벨을 필수로 주입한다. |

### 4대 표준 라벨링 및 기본 모델/리전 정책
- **필수 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-connector`, `env=sample`, `created-by=customer-engineer`
- **Gemini 기본 모델 및 호출 리전**: 실행 코드 기본 모델 ID는 `gemini-4-hydrogen`, Discovery Engine 및 Gemini 호출 리전은 `global`을 적용한다.
- **일반 인프라 기본 리전**: 일반 GCP 인프라 리소스는 `asia-northeast3`를 기본값으로 사용한다.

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

# 시스템 설계서 (SDD): Gemini Enterprise 에이전트 마켓플레이스 차단 및 사내 거버넌스 진단기 (gemini-enterprise-governance-guard)

본 문서는 `gemini-enterprise-governance-guard`의 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 보안 경계 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, CLI 옵션 및 구현 명세는 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User Interaction"]
        User["사내 임직원 (엔드유저)"] -->|"SSO 로그인 및 에이전트 접근"| GEApp["Gemini Enterprise app<br/>(웹 대화형 포털)"]
        SecAdmin["사내 CISO / 보안 거버넌스팀"] -->|"1. 거버넌스 감사 실행"| CLI["진단 컨트롤러<br/>(diagnose.py)"]
    end

    subgraph Layer2["Layer 2: Security & Governance Boundary"]
        WIFCheck{"Workforce Identity Federation<br/>(Entra ID 클레임 매핑: email, name)"}
        MarketplacePolicy{"외부 마켓플레이스 차단 정책<br/>(allowMarketplaceAgents=false)"}
        SkillGuard{"사내 승인 스킬 체이닝 정책<br/>(미승인 외부 웹훅 차단)"}
    end

    subgraph Layer3["Layer 3: Hosting Runtime & Audit Engine"]
        Engine["에이전트 거버넌스 감사 엔진<br/>(마켓플레이스, 스킬, WIF 무결성 검증)"]
        FixGen["거버넌스 복구 매니페스트 생성기<br/>(WIF attribute mapping & CLI 처방)"]
        Engine --> FixGen
    end

    subgraph Layer4["Layer 4: Target Backend & Identity Services"]
        DiscEng["Discovery Engine<br/>(사내 승인 에이전트 및 스킬 레지스트리)"]
        IAMWIF["Cloud IAM Workforce Pools<br/>(IdP 토큰 교환 및 속성 매핑)"]
        EntraID["Microsoft Entra ID<br/>(기업 외부 IdP 테넌트)"]
    end

    GEApp -->|"2. SSO 인증 요청"| WIFCheck
    WIFCheck -->|"토큰 교환"| IAMWIF
    IAMWIF -.->|"SAML/OIDC 연동"| EntraID
    GEApp -->|"3. 에이전트 마켓플레이스 요청"| MarketplacePolicy
    GEApp -->|"4. 도구 호출 검증"| SkillGuard

    CLI -->|"정책 및 WIF 실시간 실사"| Layer2
    Engine -->|"에이전트 목록 검증"| DiscEng
    FixGen -->|"5. 복구 처방 가이드 출력"| SecAdmin

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class User,GEApp,SecAdmin,CLI portal;
    class WIFCheck,MarketplacePolicy,SkillGuard security;
    class Engine,FixGen runtime;
    class DiscEng,IAMWIF,EntraID backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor SecAdmin as CISO / 보안 거버넌스 관리자
    participant CLI as 진단 CLI (diagnose.py)
    participant DiscAPI as Discovery Engine API (앱 & 스킬)
    participant WIFAPI as Cloud IAM API (Workforce Pools)
    participant Entra as Microsoft Entra ID (외부 IdP)

    SecAdmin->>CLI: python diagnose.py --ge-app-id APP_ID

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 마켓플레이스 차단 및 등록 스킬 무결성 감사
    CLI->>DiscAPI: getEngine(APP_ID)
    DiscAPI-->>CLI: allowMarketplaceAgents 상태 반환
    CLI->>DiscAPI: listAgents() & listTools()
    DiscAPI-->>CLI: 사내 등록 스킬 및 외부 웹훅 목록 반환
    CLI->>CLI: 사내 미승인 외부 스킬 존재 여부 교차 검증
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: Workforce Identity Federation SSO 속성 매핑 실사
    CLI->>WIFAPI: listWorkforcePools() & getProvider()
    WIFAPI-->>CLI: attributeMapping & attributeCondition 반환
    CLI->>CLI: 필수 클레임(google.subject, attribute.user_email, attribute.display_name) 매핑 검증
    opt 속성 매핑 누락 감지 시
        CLI->>CLI: SSO 400 Bad Request 위험 판정 및 gcloud update 명령어 합성
    end
    end

    CLI-->>SecAdmin: 3대 거버넌스 판정 매트릭스 표 및 report.md 생성
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **3대 거버넌스 통합 감사**: 외부 공개 에이전트 마켓플레이스 차단(`allowMarketplaceAgents`), 사내 미승인 서드파티 스킬 체이닝 차단, Microsoft Entra ID Workforce Identity Federation(WIF) OIDC/SAML 필수 클레임(`google.subject`, `attribute.user_email`, `attribute.display_name`) 매핑 무결성을 단일 실행으로 교차 감사한다.
- **즉시 실행 가능한 복구 처방**: 결함 탐지 시 단순 경고에 그치지 않고 `gcloud iam workforce-pools providers update-oidc` 등 정확한 CLI 복구 명령을 자동 합성한다.

### 보안 경계 및 최소 권한 설계
- **읽기 전용 감사 경계**: 진단 도구는 `roles/discoveryengine.viewer`와 `roles/iam.workforcePoolViewer` 읽기 전용 최소 권한만 요구하며, 실제 정책 변경이나 스킬 일시 중지(Suspend)는 보안 관리자의 명시적 검토 후 수동 집행한다.
- **민감 정보 비식별화**: 감사 결과와 가상 실행 리포트에 실제 사내 IdP 테넌트 정보나 사용자 이메일을 하드코딩하지 않는다.

### 회복 탄력성 및 가상 실행 설계
- **비대화형 자동화 및 JSON 출력**: `sys.stdin.isatty()` 검증과 `--json` 옵션을 통해 정기 보안 감사 파이프라인에 멈춤(Hang) 없이 연동된다.
- **결정론적 가상 실행 (`--dry-run`)**: 외부 API 호출 없이 내장 모의 거버넌스 및 WIF 데이터로 3대 위험 판정 흐름을 1초 내에 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| NFR ID | 항목 | 기술 규격 및 검증 기준 |
| :--- | :--- | :--- |
| **NFR-01** | 최소 IAM 권한 준수 | 진단에 필요한 최소 읽기 권한(`roles/discoveryengine.viewer`, `roles/iam.workforcePoolViewer`)만을 요구한다. |
| **NFR-02** | 비대화형 환경 호환성 | `sys.stdin.isatty()` 검증으로 백그라운드 태스크나 CI/CD 실행 시 입력 대기 없이 안전하게 동작한다. |
| **NFR-03** | 민감 정보 비식별화 | 실제 프로젝트 ID나 PII를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다. |
| **NFR-04** | 4대 표준 리소스 라벨링 | Workforce Identity 풀 공급업체 및 관련 클라우드 리소스 생성 시 4대 표준 라벨을 필수로 주입한다. |

### 4대 표준 라벨링 및 기본 리전 정책
- **필수 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-governance-guard`, `env=sample`, `created-by=customer-engineer`
- **기본 리전**: Workforce Identity Pools 및 Gemini Enterprise 엔진 제어 평면은 `global`을 적용한다.

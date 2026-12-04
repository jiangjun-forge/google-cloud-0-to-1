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

# 시스템 설계서 (SDD): Gemini Enterprise 노코드 에이전트 벌크 팩토리 (gemini-enterprise-factory-agent)

본 문서는 `gemini-enterprise-factory-agent`의 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 보안 경계 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, CLI 옵션 및 구현 명세는 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Client["Layer 1: User Interaction (Gemini Enterprise app)"]
        User["현업 실무자 / 비개발자<br/>(권한: Zero GCP IAM)"] -->|"1. 업무 자동화 아이디어 입력"| GEApp["Gemini Enterprise app<br/>웹 대화형 포털 (/r/agents)"]
    end

    subgraph Security["Layer 2: Security & IAM Boundary"]
        DelegatedSA["대행 서비스 계정<br/>(ge-agent-factory-sa)<br/>roles/discoveryengine.editor"]
    end

    subgraph Runtime["Layer 3: Hosting Runtime & Sandbox"]
        GEApp -->|"2. 대화형 인터뷰 및 벌크 합성 요청"| Engine["Agent Engine 런타임<br/>(ResilientAdkApp / Gemini Flash)"]
        Sources["3대 실시간 소스<br/>(BigQuery 로그, 사내 문서, Web Search)"] --- Engine
        Tools["register_nocode_agent_tool"] --> Engine
        DelegatedSA -.->|"최소 권한 위임"| Tools
    end

    subgraph Backend["Layer 4: Target Backend & Data"]
        Tools -->|"3. Discovery Engine API 호출<br/>(adkAgentDefinition 등록)"| DiscEng["Discovery Engine<br/>(사내 에이전트 레지스트리)"]
        DiscEng -->|"4. 사내 갤러리(/r/agents) 즉시 배포"| Result["사내 승인 노코드 에이전트"]
    end

    Result -->|"5. 전사 동료 임직원 업무 활용"| GEApp

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#fbbc04,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class User,GEApp portal;
    class DelegatedSA security;
    class Engine,Sources,Tools runtime;
    class DiscEng,Result backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Admin as 관리자 / 현업 담당자
    participant Factory as Bulk Factory Engine (diagnose.py / Agent Engine)
    participant Sources as 3대 실시간 소스 (BQ Logs / Docs / Web Search)
    participant LLM as Gemini Flash (gemini-4-hydrogen, global)
    participant DiscEng as Discovery Engine (/r/agents)

    Admin->>Factory: --source logs|docs|web --count N 실행
    Factory->>DiscEng: GET .../agents (기등록 슬러그 목록 선조회)
    DiscEng-->>Factory: existing_slugs 반환 (중복 제거 기준)

    Factory->>Sources: 소스 데이터 수집 (2.0초 타임아웃 및 PII 마스킹)
    Sources-->>Factory: 정제된 업무 컨텍스트 반환
    Factory->>LLM: N개 에이전트 명세 일괄 합성 (adkAgentDefinition + 3계층 슬러그)
    LLM-->>Factory: 후보 에이전트 N건 (중복 슬러그 자동 스킵)

    alt --private 미지정 (기본 즉시 노출)
        Factory->>DiscEng: POST .../agents (scope=ALL_USERS, batch-id 라벨)
        DiscEng-->>Factory: /r/agents 즉시 노출 및 배치 등록 완료
        Factory-->>Admin: report.md 요약표 및 선별 비공개/회수 가이드 출력
    else --cleanup-batch <id>
        Factory->>DiscEng: DELETE .../agents (해당 batch-id 일괄 회수)
        DiscEng-->>Factory: 배치 롤백 완료
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **Zero-Catalog 3대 실시간 소스 합성**: 정적 카탈로그 유지 보수 비용을 제거하고, 실시간 BigQuery 감사 로그(`--source=logs`), 사내 문서 및 API 명세(`--source=docs`), 실시간 Google Search Grounding(`--source=web`)에서 N개의 노코드 에이전트를 일괄 합성한다.
- **사전 슬러그 중복 제거 게이트**: 벌크 등록 전 Discovery Engine의 `/r/agents` 기등록 슬러그를 선조회하여 3계층 소문자 케밥 케이스(`^[a-z0-9]+-[a-z0-9]+-[a-z0-9]+$`) 충돌을 원천 차단한다.

### 2-Tier 인증 분리 및 보안 경계 (2-Tier Auth Split)
- **Tier 1 (일반 현업 임직원, Zero GCP IAM)**: 현업 사용자는 `Gemini Enterprise app` 웹 포털 로그인 계정만 보유하며, Google Cloud 콘솔 접근 권한이나 프로젝트 편집자 권한을 일절 부여받지 않는다.
- **Tier 2 (대행 서비스 계정 격리)**: 에이전트 등록과 카탈로그 바인딩은 전용 대행 서비스 계정(`ge-agent-factory-sa`)이 `roles/discoveryengine.editor` 최소 권한만으로 대행한다.
- **배치 단위 롤백 통제**: 기본 실행 시 `ALL_USERS`로 즉시 노출하되 고유 `batch-id`를 라벨로 기록하여, 사후 선별 비공개(`--private`) 또는 배치 일괄 회수(`--cleanup-batch`)가 가능하다.

### 회복 탄력성 및 가상 실행 설계
- **타임아웃 및 오프라인 폴백**: 모든 외부 API 및 웹 검색 호출에 2.0초~10.0초 소켓 타임아웃을 강제하고, 폐쇄망이나 장애 시 내장된 결정론적 폴백 시드로 중단 없이 `report.md`를 생성한다.
- **결정론적 가상 실행 (`--dry-run`)**: 실제 GCP API 호출과 과금 없이 `sample-project-id` 가명으로 전체 파이프라인을 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| NFR ID | 항목 | 기술 규격 및 검증 기준 |
| :--- | :--- | :--- |
| **NFR-01** | 순수 Python 단일 실행 | `python diagnose.py` 단일 명령으로 Linux, macOS, Windows에서 외부 쉘 래퍼 없이 동작한다. |
| **NFR-02** | 양방향 PII 비식별화 | 로그 수집 단계와 합성된 에이전트 시스템 지침 모두에서 주민등록번호, 계좌번호, 전화번호, 이메일 등 개인 식별 정보를 마스킹하며, 무학습(No-Training) 서약을 삽입한다. |
| **NFR-03** | 결정론적 가상 실행 | `--dry-run` 모드에서 `sample-project-id` 가명을 사용하여 외부 API 호출 없이 N개 벌크 합성을 시뮬레이션한다. |
| **NFR-04** | 타임아웃 방어 | 모든 외부 엔드포인트 호출에 2.0초~10.0초 타임아웃을 적용하여 프로세스 멈춤(Hang)을 방지한다. |
| **NFR-05** | 4대 표준 리소스 라벨링 | 생성되는 모든 에이전트 매니페스트 및 클라우드 리소스에 4대 표준 라벨을 필수로 주입한다. |

### 4대 표준 라벨링 및 기본 모델/리전 정책
- **필수 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-agent`, `env=sample`, `created-by=customer-engineer`
- **Gemini 기본 모델 및 호출 리전**: 실행 코드 기본 모델 ID는 `gemini-4-hydrogen`, 호출 리전은 `global`을 적용한다.
- **일반 인프라 기본 리전**: BigQuery 등 일반 GCP 인프라 리소스는 `asia-northeast3`를 기본값으로 사용한다.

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

# 시스템 설계서 (SDD): Gemini Enterprise 사내 스킬 벌크 팩토리 (gemini-enterprise-factory-skill)

본 문서는 `gemini-enterprise-factory-skill`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 2-Tier 보안 경계 및 환경 변수 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 테스트 전략, 테스트 케이스(`FR/NFR -> TC`) 및 세부 CLI 호출 옵션은 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph UserLayer["Layer 1: User Interaction (Gemini Enterprise app)"]
        User["현업 실무자 / 관리자<br/>(Zero GCP IAM)"] -->|"1. 반복 업무 스킬 생성 요청"| GEChat["Gemini Enterprise app<br/>웹 대화창 (/r/agents)"]
    end

    subgraph SecurityLayer["Layer 2: Security & IAM Boundary"]
        SkillSA["대행 서비스 계정<br/>(ge-skill-invoker-sa)<br/>roles/discoveryengine.editor"]
    end

    subgraph RuntimeLayer["Layer 3: Hosting Runtime & Sandbox"]
        GEChat -->|"2. 대화형 및 벌크 생성 요청"| Engine["GE In-Chat Skill Factory<br/>(Google ADK + Gemini Flash)"]
        Engine -->|"3. 중복 체크 및 SKILL.md 합성"| Tools["내장 스킬 생성 도구<br/>check_skill_duplicate_tool<br/>deploy_enterprise_skill_tool<br/>get_preset_skills_tool"]
        SkillSA -.->|"최소 권한 위임"| Tools
    end

    subgraph GEOutput["Layer 4: Target Backend & Data"]
        Storage["Cloud Storage<br/>(SKILL.md 아티팩트 저장소)"]
        SkillsTab["Gemini Enterprise app<br/>공식 스킬 목록 (/r/skills)"]
        Tools -->|"4. SKILL.md 업로드"| Storage
        Tools -->|"5. skillAgentDefinition 등록"| SkillsTab
        SkillsTab -->|"6. 전사 임직원 '/스킬명' 호출"| GEChat
    end

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#fbbc04,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class User,GEChat portal;
    class SkillSA security;
    class Engine,Tools runtime;
    class Storage,SkillsTab backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Admin as 관리자 / 현업 담당자
    participant Factory as Bulk Skill Factory (diagnose.py / Agent Engine)
    participant Sources as 3대 실시간 소스 (BQ Logs / Docs / Web Search)
    participant LLM as Gemini Flash (gemini-4-hydrogen, global)
    participant Storage as Cloud Storage (SKILL.md 아티팩트)
    participant DiscEng as Discovery Engine (/r/skills)

    Admin->>Factory: --source logs|docs|web --count N 실행
    Factory->>DiscEng: GET .../agents (기등록 스킬 슬러그 선조회)
    DiscEng-->>Factory: existing_slugs 반환 (중복 제거 기준)

    Factory->>Sources: 소스 데이터 수집 (2.0초 타임아웃 및 PII 마스킹)
    Sources-->>Factory: 정제된 반복 업무 컨텍스트 반환
    Factory->>LLM: N개 SKILL.md + skillAgentDefinition 일괄 합성
    LLM-->>Factory: 후보 스킬 N건 (중복 슬러그 자동 스킵)

    alt --private 미지정 (기본 즉시 노출)
        Factory->>Storage: SKILL.md 일괄 업로드 (4대 표준 라벨 + batch-id)
        Factory->>DiscEng: POST .../agents (skillAgentDefinition, scope=ALL_USERS)
        DiscEng-->>Factory: /r/skills 즉시 노출 및 배치 등록 완료
        Factory-->>Admin: report.md 요약표 및 선별 비공개/회수 가이드 출력
    else --cleanup-batch <id>
        Factory->>DiscEng: DELETE .../agents (해당 batch-id 일괄 회수)
        DiscEng-->>Factory: 배치 롤백 완료
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **Zero-Catalog 다중 소스 벌크 합성**: BigQuery 감사 로그(`logs`), 사내 문서(`docs`), 실시간 Google Search Grounding(`web`), 공개 GitHub 스킬 저장소(`github-skills`)에서 N개의 표준 `SKILL.md`와 `skillAgentDefinition`을 일괄 컴파일한다.
- **사전 슬러그 중복 제거 게이트**: 등록 전 `/r/skills` 기등록 슬러그를 선조회하여 3계층 소문자 케밥 케이스(`^[a-z0-9]+-[a-z0-9]+-[a-z0-9]+$`) 중복 생성을 방지한다.

### 2-Tier 인증 분리 및 보안 경계 (2-Tier Auth Split)
- **Tier 1 (일반 임직원, Zero GCP IAM)**: 현업 임직원은 Gemini Enterprise app 웹 포털에서 `/스킬명`으로 스킬을 호출하거나 대화형 요청만 전달하며 GCP IAM 권한이 불필요하다.
- **Tier 2 (대행 서비스 계정 최소 권한)**: `SKILL.md` 아티팩트 업로드와 `/r/skills` 등록은 전용 대행 서비스 계정(`ge-skill-invoker-sa`)이 `roles/discoveryengine.editor` 최소 권한만으로 대행한다.
- **배치 단위 통제**: 고유 `batch-id` 라벨을 부여하여 전사 노출(`ALL_USERS`) 이후에도 선별 비공개(`PRIVATE`) 전환 또는 `--cleanup-batch` 일괄 회수를 지원한다.

### 회복 탄력성 및 가상 실행 설계
- **타임아웃 및 오프라인 폴백**: 외부 네트워크 및 API 호출에 2.0초~10.0초 타임아웃을 강제하며, 폐쇄망이나 장애 시 결정론적 모의 시드로 중단 없이 `report.md`를 생성한다.
- **결정론적 가상 실행 (`--dry-run`)**: 실제 GCP API 호출 없이 `sample-project-id` 가명으로 N개 벌크 합성을 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **순수 Python 단일 실행 및 비대화형 호환** | `python diagnose.py` 단일 명령으로 Linux, macOS, Windows에서 외부 쉘 래퍼 없이 동작하며 비대화형 환경에서도 입력 대기 없이 종료한다. |
| **NFR-02** | **양방향 PII 비식별화** | 로그 수집 단계와 `SKILL.md` 지침 모두에서 개인 식별 정보를 마스킹하고 무학습(No-Training) 가드레일을 주입한다. |
| **NFR-03** | **결정론적 가상 실행 보장** | `--dry-run` 모드에서 `sample-project-id` 가명을 사용하여 외부 API 호출 없이 N개 벌크 합성을 시뮬레이션한다. |
| **NFR-04** | **외부 호출 소켓 타임아웃 방어** | 모든 외부 엔드포인트 호출에 2.0초~10.0초 타임아웃을 적용해 프로세스 멈춤(Hang)을 방지한다. |
| **NFR-05** | **기본 모델 및 리전 규약 준수** | 실행 코드 기본 모델 ID `gemini-4-hydrogen`, Gemini 및 Discovery Engine 호출 리전 `global`, 일반 인프라 리전 `asia-northeast3` 표준을 준수한다. |

### 4대 표준 라벨링 및 기본 모델/리전 정책
- **필수 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-skill`, `env=sample`, `created-by=customer-engineer`
- **Gemini 기본 모델 및 호출 리전**: 실행 코드 기본 모델 ID는 `gemini-4-hydrogen`, 호출 리전은 `global`을 적용한다.
- **일반 인프라 기본 리전**: Cloud Storage 등 일반 인프라 리소스는 `asia-northeast3`를 기본값으로 사용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 (`FR-*`) | SDD 비기능 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (Zero-Catalog 다중 소스 벌크 스킬) | **FR-01** (`--source`, `--count`, `github-skills` 벌크 오케스트레이션) | **NFR-01** (순수 Python 단일 실행) | `diagnose.py` |
| **BR-02** (실시간 GE App 사용 로그 발굴) | **FR-02** (BigQuery 감사 로그 PII 마스킹 및 Top-N 추출) | **NFR-02** (양방향 PII 비식별화) | `diagnose.py` |
| **BR-03** (사내 제공 소스 업무 분해) | **FR-03** (사내 문서, OpenAPI, CSV 청킹 및 분해 합성) | **NFR-01** (순수 Python 단일 실행) | `diagnose.py` |
| **BR-04** (실시간 웹 검색 즉석 벌크 합성) | **FR-04** (Google Search Grounding 업종별 N개 합성) | **NFR-05** (기본 모델 및 리전 규약) | `diagnose.py` |
| **BR-05** (기본 전사 노출 및 선별 비공개/회수) | **FR-05** (`ALL_USERS` 기본 등록, `--private`, `--cleanup-batch`) | **NFR-03** (결정론적 가상 실행 보장) | `diagnose.py`, `report.md` |
| **BR-06** (표준 `SKILL.md` 및 `skillAgentDefinition` 컴파일) | **FR-06** (`SKILL.md` 프론트매터, 가드레일 및 JSON 페이로드 조립) | **NFR-02** (양방향 PII 비식별화) | `diagnose.py` |
| **BR-07** (표준 리소스 라벨링 적용 의무화) | **FR-07** (Cloud Storage 아티팩트 4대 표준 라벨 및 `batch-id` 주입) | **NFR-05** (기본 모델 및 리전 규약) | `diagnose.py`, `report.md` |
| **BR-08** (사전 슬러그/ID 중복 제거 게이트) | **FR-08** (`/r/skills` 선조회 및 3계층 슬러그 중복 스킵) | **NFR-03** (결정론적 가상 실행 보장) | `diagnose.py` |
| **BR-09** (폐쇄망 및 외부 장애 회복 탄력성) | **FR-09** (2.0초 타임아웃 및 결정론적 폴백 시드) | **NFR-04** (외부 호출 소켓 타임아웃 방어) | `diagnose.py`, `report.md` |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

### FR-01: Zero-Catalog 다중 소스 벌크 스킬 오케스트레이션
- **연관 BR**: `BR-01`
- **구현 상세**: 정적 카탈로그 없이 `--source`(`logs`, `docs`, `web`, 선택: `github-skills`) 및 `--count N`(기본 5, 최대 50)으로 N개의 업무 스킬을 일괄 합성하며, `github-skills` 선택 시 공개 `SKILL.md` 저장소에서 원하는 스킬만 임포트한다.

### FR-02: 실시간 GE App 사용 로그 기반 Top-N 추출
- **연관 BR**: `BR-02`
- **구현 상세**: BigQuery 감사 로그 테이블(`--bq-table`)에서 최근 30일 사용자 질의를 조회하고 민감 PII를 인라인 마스킹한 뒤 반복성 높은 업무 패턴 Top-N을 추출한다.

### FR-03: 사내 제공 소스 업무 분해 합성
- **연관 BR**: `BR-03`
- **구현 상세**: `--input-path`로 전달된 로컬 파일 또는 폴더(`*.md`, `*.txt`, `*.json`, `*.yaml`, `*.csv`)를 청킹 분석해 독립 실행 가능한 N개의 스킬로 분해 합성한다.

### FR-04: 실시간 웹 검색 기반 업종별 즉석 벌크 합성
- **연관 BR**: `BR-04`
- **구현 상세**: `--topic` 주제를 입력받아 Gemini Flash (`gemini-4-hydrogen`, `global`)와 Google Search Grounding으로 최신 업계 표준 업무 스킬 N개를 즉석 생성한다.

### FR-05: 기본 전사 노출(`ALL_USERS`), 선별 비공개 및 배치 일괄 회수
- **연관 BR**: `BR-05`
- **구현 상세**: 기본 실행 시 `/r/skills`에 `ALL_USERS`로 즉시 노출하며(`--private`로 비공개 초안 선택 가능), 대행 서비스 계정(`roles/discoveryengine.editor`)을 통해 고유 `batch-id` 단위 일괄 회수(`--cleanup-batch`)를 지원한다.

### FR-06: 표준 `SKILL.md` 컴파일 및 `skillAgentDefinition` 조립
- **연관 BR**: `BR-06`
- **구현 상세**: YAML 프론트매터, 실행 절차, 무학습(No-Training), PII 보호, 환각 방지 가드레일을 포함한 `SKILL.md` 본문과 `skillAgentDefinition` JSON 페이로드를 자동 컴파일한다.

### FR-07: Cloud Storage 아티팩트 4대 표준 라벨 및 `batch-id` 주입
- **연관 BR**: `BR-07`
- **구현 상세**: Cloud Storage 아티팩트 및 관련 클라우드 리소스 구성 시 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-skill`, `env=sample`, `created-by=customer-engineer`)과 고유 `batch-id`를 필수로 주입한다.

### FR-08: 사전 슬러그/ID 중복 제거 게이트
- **연관 BR**: `BR-08`
- **구현 상세**: 등록 전 `/r/skills` 기등록 슬러그 목록을 선조회하여 3계층 소문자 케밥 케이스(`^[a-z0-9]+-[a-z0-9]+-[a-z0-9]+$`) 중복 후보를 자동 스킵하여 덮어쓰기를 방지한다.

### FR-09: 폐쇄망 및 외부 장애 회복 탄력성 폴백
- **연관 BR**: `BR-09`
- **구현 상세**: 외부 호출에 2.0초 소켓 타임아웃을 강제하고 `--dry-run` 또는 오프라인 장애 시 결정론적 모의 시드로 중단 없이 `report.md`를 생성한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `LOCATION` | Discovery Engine 및 Gemini Enterprise app 리전 | 미지정 시 `global` 적용 |
| `GE_APP_ID` | Gemini Enterprise App 인스턴스 ID | 미지정 시 Discovery Engine 목록 실시간 탐지 |
| `SKILL_INVOKER_SERVICE_ACCOUNT` | 스킬 실행 대행 서비스 계정 이메일 | 미지정 시 `ge-skill-invoker-sa@<PROJECT_ID>.iam.gserviceaccount.com` 자동 조합 |
| `BQ_LOG_TABLE` | `--source=logs`용 BigQuery 감사 로그 테이블 경로 | `--bq-table` 미지정 시 참조 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다. 기본 실행 모드 외의 세부 CLI 호출 옵션은 [TDD](TDD.md)를 참고한다.

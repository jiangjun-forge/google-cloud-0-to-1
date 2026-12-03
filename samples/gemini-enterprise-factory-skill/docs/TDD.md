<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# Gemini Enterprise 자율형 사내 스킬 벌크 팩토리 기술 상세 설계서 (TDD)

본 문서는 정적 카탈로그 없이 **실시간 GE App 사용 로그(BigQuery), 고객 제공 사내 문서/API 스펙, 실시간 웹 검색(Google Search Grounding)** 3대 소스를 입력받아 원하는 수량(`N`개)의 업무 스킬(`SKILL.md` / `skillAgentDefinition`)을 중복 없이 일괄 합성 및 배치 등록하는 스킬 벌크 팩토리의 기술 상세 설계서다.

---

## 1. 시스템 아키텍처 및 런타임 상호작용 시퀀스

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

## 2. 요구 사항 추적성 매핑 (Traceability Matrix)

| 비즈니스 요구 사항 (BRD) | 기능적 기술 요구 사항 (FR) | 비기능적 기술 요구 사항 (NFR) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (Zero-Catalog 다중 소스 벌크 스킬) | **FR-01** (`--source`, `--count` 벌크 오케스트레이션) | **NFR-01** (순수 Python 단일 실행) | `diagnose.py` |
| **BR-02** (실시간 GE App Usage 로그 발굴) | **FR-02** (BigQuery 감사 로그 PII 마스킹 및 Top-N 추출) | **NFR-02** (양방향 PII 보호 및 가명화) | `diagnose.py` |
| **BR-03** (고객 제공 소스 업무 분해) | **FR-03** (사내 문서/OpenAPI/CSV 청킹 및 분해 합성) | **NFR-01**, **NFR-03** | `diagnose.py` |
| **BR-04** (실시간 웹 검색 즉석 벌크 합성) | **FR-04** (Google Search Grounding 업종별 N개 합성) | **NFR-04** (2.0초 타임아웃 및 폴백) | `diagnose.py` |
| **BR-05** (기본 전사 노출 및 선별 비공개/회수) | **FR-05** (`ALL_USERS` 기본 등록, `--private` 및 `--cleanup-batch`) | **NFR-03** (결정론적 가상 실행 보장) | `diagnose.py`, `report.md` |
| **BR-06** (`SKILL.md` 및 `skillAgentDefinition` 컴파일) | **FR-06** (표준 `SKILL.md` 및 Cloud Storage URI 조립) | **NFR-02** | `diagnose.py` |
| **BR-07** (표준 리소스 라벨링 의무화) | **FR-06** (4대 표준 라벨 + `batch-id` 주입) | **NFR-01** | `diagnose.py` |
| **BR-08** (사전 슬러그/ID 중복 제거 게이트) | **FR-07** (`/r/skills` 선조회 및 3계층 슬러그 중복 스킵) | **NFR-03** | `diagnose.py` |
| **BR-09** (폐쇄망 및 외부 장애 회복 탄력성) | **FR-04**, **FR-08** (타임아웃 및 결정론적 폴백 시드) | **NFR-04** | `diagnose.py` |

---

## 3. 기능 기술 요구 사항 명세 (Functional Requirements)

### FR-01: Zero-Catalog 다중 소스 벌크 오케스트레이션 (`--source`, `--count`)
- 정적 카탈로그 파일 의존성을 제거하고 `--source`(`logs`, `docs`, `web`, 선택: `github-skills`) 및 `--count N`(기본값 5, 최대 50) 인자로 N개의 업무 스킬을 단일 파이프라인에서 일괄 생성한다.
- IT/데이터 팀용으로 `--source=github-skills`(`--repo-url https://github.com/google/skills`) 선택 시 공개 `SKILL.md` 저장소에서 원하는 스킬만 임포트해 `skillAgentDefinition`으로 변환한다.
- 공통 환경 변수(`PROJECT_ID`, `LOCATION=global`, `GE_APP_ID`, `GEMINI_MODEL=gemini-4-hydrogen`)를 계층형 폴백으로 자동 탐지한다.

### FR-02: 실시간 GE App Usage 로그 기반 Top-N 추출 (`--source=logs`)
- BigQuery 감사 로그 테이블(`BQ_LOG_TABLE` 또는 `cloudaudit_googleapis_com_data_access`)에서 최근 30일 사용자 질의를 조회한다.
- 민감 PII를 인라인 마스킹한 뒤 반복성 높은 업무 패턴 Top-N을 추출하여 스킬 후보로 변환한다.

### FR-03: 고객 제공 소스 업무 분해 합성 (`--source=docs`)
- `--input-path`로 전달된 로컬 파일 또는 디렉터리(`*.md`, `*.txt`, `*.json`, `*.yaml`, `*.csv`)를 읽어 독립 실행 가능한 N개의 스킬로 분해 합성한다.

### FR-04: 실시간 웹 검색 기반 업종별 즉석 벌크 합성 (`--source=web`)
- `--topic`(예: `"국내 제조업 구매/품질/설비 점검"`)을 입력받아 Gemini Flash (`gemini-4-hydrogen`, `global`)와 Google Search Grounding으로 최신 표준 스킬 N개를 즉석 생성한다.

### FR-05: 기본 전사 노출(`ALL_USERS`) 및 선별 비공개/회수(`--private`, `--cleanup-batch`)
- 기본 실행 시 생성된 스킬을 `/r/skills`에 `ALL_USERS`로 즉시 노출해 요청자가 바로 확인·호출할 수 있게 하며(`--private`로 비공개 생성 선택 가능), 고유 `batch-id`(`bulk-YYYYMMDD-HHMMSS`)를 부여한다.
- 일반 임직원(Zero IAM)이 호출하므로 전용 대행 서비스 계정에는 수퍼 권한 대신 최소 권한(`roles/discoveryengine.editor`)만 부여한다.
- 관리자 검토 후 불필요한 항목만 `PRIVATE`으로 내리거나 `--cleanup-batch <id>`로 해당 배치 전체를 안전하게 회수한다.

### FR-06: `SKILL.md` 컴파일 및 `skillAgentDefinition` 조립
- YAML 프론트매터, 실행 절차, 무학습/PII 보호/환각 방지 가드레일을 포함한 `SKILL.md`를 생성하고 Cloud Storage에 업로드(4대 표준 라벨 `managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-skill,env=sample,created-by=customer-engineer` 포함)한다.
- `skillAgentDefinition` 페이로드를 조립해 `/r/skills`에 등록한다.

### FR-07: 사전 슬러그/ID 중복 제거 게이트
- 벌크 합성 전 `/r/skills` 기등록 슬러그 목록을 선조회하고, 3계층 소문자 케밥 케이스(`^[a-z0-9]+-[a-z0-9]+-[a-z0-9]+$`)가 일치하는 후보는 자동 스킵한다.

### FR-08: 폐쇄망 및 외부 장애 회복 탄력성
- 외부 네트워크 및 API 호출에 2.0초 소켓 타임아웃을 강제하고, `--dry-run` 또는 오프라인 장애 시 결정론적 모의 합성 시드로 중단 없이 `report.md`를 생성한다.

---

## 4. 비기능 기술 요구 사항 명세 (Non-Functional Requirements)

- **NFR-01 (순수 Python 단일 실행)**: `python diagnose.py` 단일 명령으로 Linux/macOS/Windows에서 동작한다.
- **NFR-02 (양방향 PII 보호)**: 로그 수집 단계와 `SKILL.md` 지침 모두에서 개인 식별 정보를 마스킹한다.
- **NFR-03 (결정론적 가상 실행)**: `--dry-run` 모드에서는 `sample-project-id` 가명을 사용해 외부 API 호출 없이 N개 벌크 합성을 시뮬레이션한다.
- **NFR-04 (타임아웃 방어)**: 모든 외부 엔드포인트 호출에 2.0초~10.0초 타임아웃을 적용해 프로세스 멈춤(Hang)을 방지한다.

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

# 기술 상세 설계서 (TDD): Gemini Enterprise 사내 스킬 벌크 팩토리 (gemini-enterprise-factory-skill)

본 문서는 정적 카탈로그 없이 실시간 BigQuery 사용 로그, 사내 제공 문서 및 API 스펙, 실시간 Google Search Grounding, 공개 GitHub 스킬 저장소에서 N개의 업무 스킬(`SKILL.md` 및 `skillAgentDefinition`)을 중복 없이 일괄 합성 및 배치 등록하는 `gemini-enterprise-factory-skill`의 CLI 옵션, 환경 변수, 기능 구현 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 토폴로지와 시퀀스 및 비기능 거버넌스 규약은 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (BR-*) | SDD (NFR-*) | TDD (FR-*) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (Zero-Catalog 다중 소스 벌크 스킬) | **NFR-01** (순수 Python 단일 실행) | **FR-01** (`--source`, `--count` 벌크 오케스트레이션) | `diagnose.py` |
| **BR-02** (실시간 GE App 사용 로그 발굴) | **NFR-02** (양방향 PII 비식별화) | **FR-02** (BigQuery 감사 로그 PII 마스킹 및 Top-N 추출) | `diagnose.py` |
| **BR-03** (사내 제공 소스 업무 분해) | **NFR-01**, **NFR-03** | **FR-03** (사내 문서, OpenAPI, CSV 청킹 및 분해 합성) | `diagnose.py` |
| **BR-04** (실시간 웹 검색 즉석 벌크 합성) | **NFR-04** (타임아웃 방어) | **FR-04** (Google Search Grounding 업종별 N개 합성) | `diagnose.py` |
| **BR-05** (기본 전사 노출 및 선별 비공개/회수) | **NFR-03** (결정론적 가상 실행) | **FR-05** (`ALL_USERS` 기본 등록, `--private`, `--cleanup-batch`) | `diagnose.py`, `report.md` |
| **BR-06** (`SKILL.md` 및 `skillAgentDefinition` 컴파일) | **NFR-02** (양방향 PII 비식별화) | **FR-06** (표준 `SKILL.md` 및 Cloud Storage URI 조립) | `diagnose.py` |
| **BR-07** (표준 리소스 라벨링 의무화) | **NFR-05** (4대 표준 리소스 라벨링) | **FR-06** (4대 표준 라벨 및 `batch-id` 주입) | `diagnose.py` |
| **BR-08** (사전 슬러그/ID 중복 제거 게이트) | **NFR-03** (결정론적 가상 실행) | **FR-07** (`/r/skills` 선조회 및 3계층 슬러그 중복 스킵) | `diagnose.py` |
| **BR-09** (폐쇄망 및 외부 장애 회복 탄력성) | **NFR-04** (타임아웃 방어) | **FR-04**, **FR-08** (타임아웃 및 결정론적 폴백 시드) | `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 배포 없이 가상 실행 검증 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project` | `str` | 자동 감지 | Google Cloud 프로젝트 ID (미지정 시 자동 감지) |
| `--bq-table` | `str` | `BQ_LOG_TABLE` 또는 `""` | `--source=logs`용 BigQuery 감사 로그 테이블 |
| `--catalog` | `str` | `./catalog.yaml` | 선언적 스킬 레시피 카탈로그 경로 또는 URL |
| `--chip` | `int` | `None` | 도구 칩 번호 직접 지정 (1~25) |
| `--cleanup-batch` | `str` | `""` | 지정된 `batch-id` 스킬 배치 일괄 회수 |
| `--count` | `int` | `5` | 벌크 합성 수량 (1~50) |
| `--deploy-engine` | `bool` (플래그) | `False` | Agent Engine 프로비저닝 (기본 실행과 동일) |
| `--ge-app-id` | `str` | 자동 감지 | Gemini Enterprise App 인스턴스 ID |
| `--input-path` | `str` | `""` | `--source=docs`용 사내 문서/OpenAPI 파일 또는 폴더 경로 |
| `--interactive` | `bool` (플래그) | `False` | 로컬 대화형 번호 선택기 가동 |
| `--location` | `str` | `global` | Discovery Engine 및 Gemini Enterprise app 리전 |
| `--private` | `bool` (플래그) | `False` | 기본 전사 노출(`ALL_USERS`) 대신 비공개 초안(`PRIVATE`)으로 등록 |
| `--prompt` | `str` | `None` | 사용자 직접 정의 연동 시스템 요구 사항 |
| `--repo-url` | `str` | `https://github.com/google/skills` | `--source=github-skills`용 공개 GitHub 스킬 저장소 URL |
| `--scaffold` | `bool` (플래그) | `False` | 로컬 단일 도구/스킬 매니페스트 합성 보조 모드 |
| `--skill-sa` | `str` | 자동 감지 | 스킬 실행 대행 서비스 계정 이메일 |
| `--source` | `str` (`logs`, `docs`, `web`, `github-skills`) | `None` | Zero-Catalog 벌크 합성 소스 |
| `--topic` | `str` | `""` | `--source=web`용 업종 또는 업무 도메인 주제 |

### 실전 호출 예시

```bash
# 1. 실시간 웹 검색 기반으로 제조업 표준 업무 스킬 10개 벌크 합성 및 /r/skills 등록
python diagnose.py --source web --topic "제조업 구매 및 품질 설비 점검" --count 10

# 2. 공개 GitHub 스킬 저장소에서 스킬 임포트 후 비공개 초안(PRIVATE) 등록
python diagnose.py --source github-skills --repo-url https://github.com/google/skills --count 5 --private

# 3. 사내 업무 매뉴얼 폴더 기반으로 반복 업무 스킬 8개 추출 및 합성
python diagnose.py --project my-gcp-project --source docs --input-path ./manuals --count 8

# 4. 특정 배치 ID의 테스트 스킬 일괄 회수
python diagnose.py --cleanup-batch bulk-20261204-093000
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `LOCATION` | Discovery Engine 및 Gemini Enterprise app 리전 | 미지정 시 `global` 적용 |
| `GE_APP_ID` | Gemini Enterprise App 인스턴스 ID | 미지정 시 Discovery Engine 목록 실시간 탐지 |
| `SKILL_INVOKER_SERVICE_ACCOUNT` | 스킬 실행 대행 서비스 계정 이메일 | 미지정 시 `ge-skill-invoker-sa@<PROJECT_ID>.iam.gserviceaccount.com` 자동 조합 |
| `BQ_LOG_TABLE` | `--source=logs`용 BigQuery 감사 로그 테이블 경로 | `--bq-table` 미지정 시 참조 |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: Zero-Catalog 다중 소스 벌크 오케스트레이션 (`--source`, `--count`)
- 정적 카탈로그 파일 의존성을 제거하고 `--source`(`logs`, `docs`, `web`, 선택: `github-skills`) 및 `--count N`(기본값 5, 최대 50) 인자로 N개의 업무 스킬을 단일 파이프라인에서 일괄 생성한다.
- IT 및 데이터 팀용으로 `--source=github-skills`(`--repo-url https://github.com/google/skills`) 선택 시 공개 `SKILL.md` 저장소에서 원하는 스킬만 임포트해 `skillAgentDefinition`으로 변환한다.
- 공통 환경 변수(`PROJECT_ID`, `LOCATION=global`, `GE_APP_ID`, `GEMINI_MODEL=gemini-4-hydrogen`)를 계층형 폴백으로 자동 탐지한다.

### FR-02: 실시간 GE App 사용 로그 기반 Top-N 추출 (`--source=logs`)
- BigQuery 감사 로그 테이블(`BQ_LOG_TABLE` 또는 `cloudaudit_googleapis_com_data_access`)에서 최근 30일 사용자 질의를 조회한다.
- 민감 PII를 인라인 마스킹한 뒤 반복성 높은 업무 패턴 Top-N을 추출하여 스킬 후보로 변환한다.

### FR-03: 사내 제공 소스 업무 분해 합성 (`--source=docs`)
- `--input-path`로 전달된 로컬 파일 또는 디렉터리(`*.md`, `*.txt`, `*.json`, `*.yaml`, `*.csv`)를 읽어 독립 실행 가능한 N개의 스킬로 분해 합성한다.

### FR-04: 실시간 웹 검색 기반 업종별 즉석 벌크 합성 (`--source=web`)
- `--topic`(예: `"국내 제조업 구매/품질/설비 점검"`)을 입력받아 Gemini Flash (`gemini-4-hydrogen`, `global`)와 Google Search Grounding으로 최신 표준 스킬 N개를 즉석 생성한다.

### FR-05: 기본 전사 노출(`ALL_USERS`) 및 선별 비공개/회수(`--private`, `--cleanup-batch`)
- 기본 실행 시 생성된 스킬을 `/r/skills`에 `ALL_USERS`로 즉시 노출해 요청자가 바로 확인 및 호출할 수 있게 하며(`--private`로 비공개 생성 선택 가능), 고유 `batch-id`(`bulk-YYYYMMDD-HHMMSS`)를 부여한다.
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

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 리포트 (`report.md`)**: 실행 시 현재 디렉터리에 자동 생성 및 덮어쓰기되며, 합성된 스킬 슬러그 목록, `SKILL.md` 요약, Cloud Storage URI, `/r/skills` 등록 상태 및 배치 회수 명령을 포함한다.
- **검증 절차**:
  - `python diagnose.py --help`: 전체 20개 CLI 플래그와 도움말 출력 정상 확인
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 종료 코드 0 반환 및 가명(`sample-project-id`) 기반 `report.md` 생성 확인

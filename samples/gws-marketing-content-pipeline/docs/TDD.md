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

# 테스트 설계서 (TDD): Google Workspace 마케팅 콘텐츠 파이프라인 (`gws-marketing-content-pipeline`)

본 문서는 `gws-marketing-content-pipeline`의 기능 요구 사항(`FR-01`~`FR-27`)과 비기능 요구 사항(`NFR-01`~`NFR-07`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 번들러(`build_bundle.py`) 및 로컬 테스트 러너(`test_pipeline.py`) 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 저장소/환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: Zero-GCP 인증 및 작업 공간 시딩(`FR-01`~`FR-02`), PLAN/SPEC 및 멀티 채널 콘텐츠 생성(`FR-03`~`FR-04`), 페르소나 합성 및 Google Forms/다면 평가/HITL 보정(`FR-05`~`FR-12`), 로컬 테스트 수이트(`FR-13`), 9대 프롬프트 외부화 및 사이드바/코파일럿/SPEC 컴파일(`FR-14`~`FR-26`), 4대 표준 라벨링(`FR-27`) 및 비기능 규약(`NFR-01`~`NFR-07`).
- **테스트 레벨**:
  - **번들 빌드 및 구문 검증**: `python3 build_bundle.py`로 9대 모듈 병합 및 `node -c bundle_apps_script.js` 구문 무결성을 확인한다.
  - **로컬 가상 E2E 및 에지 케이스 검증 (`--dry-run`)**: API 호출 없이 5단계 E2E 시나리오(`tests/test_scenario.py`)와 12개 JSON 자가 치유 에지 케이스(`tests/test_edge_cases.py`)를 검증한다.
  - **Apps Script 코어 단위 검증 (`--gas`)**: Node.js/V8 런타임에서 9대 코어 모듈 26개 단위 테스트(`tests/test_gas_units.js`)를 검증한다.
  - **라이브 API 통합 검증 (`--live`)**: Google AI Studio API Key가 제공된 환경에서 실제 `gemini-4-hydrogen` 텍스트 및 `gemini-nano-banana-2.1` 이미지 엔드포인트 응답을 검증한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01**, **FR-02**, **FR-16**~**FR-21** (Zero-GCP 인증, 시딩, 부트스트랩, 폴더 바인딩) | **TC-01**, **TC-03** | `build_bundle.py`, `bootstrap.js`, `tests/test_gas_units.js` |
| **FR-03**, **FR-04**, **FR-05**, **FR-26** (PLAN/SPEC, 멀티 채널 콘텐츠, 페르소나, 미디어 스펙) | **TC-02**, **TC-04** | `tests/test_scenario.py`, `tests/test_live_api.py` |
| **FR-06**~**FR-12**, **FR-14**~**FR-15**, **FR-22**~**FR-25** (Forms, 다면 평가, VLM, 리비전, 사이드바, 코파일럿) | **TC-02**, **TC-03** | `tests/test_scenario.py`, `tests/test_edge_cases.py`, `tests/test_gas_units.js` |
| **FR-13** (로컬 모듈러 테스트 수이트) | **TC-01**, **TC-02**, **TC-03** | `test_pipeline.py`, `tests/` |
| **FR-27** (4대 필수 표준 라벨링 적용) | **TC-05** | `README.md`, `docs/SDD.md` |
| **NFR-01**, **NFR-05** (타임아웃 및 비디오 제약 방어) | **TC-02**, **TC-03** | `tests/test_edge_cases.py`, `tests/test_gas_units.js` |
| **NFR-02**, **NFR-03**, **NFR-04**, **NFR-06**, **NFR-07** (보안, 맞춤법, 정리, 톤앤매너, 절대 경로) | **TC-01**, **TC-02**, **TC-05** | `build_bundle.py`, `test_pipeline.py`, `tests/` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: 9대 모듈 번들 빌드 및 Node.js 구문 검증
- **실행 명령 및 사전 조건**: `python3 build_bundle.py`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, `bundle_apps_script.js` 생성 및 `node -c bundle_apps_script.js` 구문 오류 0건.

### TC-02: 가상 E2E 시나리오 및 JSON 자가 치유 에지 케이스
- **실행 명령 및 사전 조건**: `python3 test_pipeline.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 종료 코드 0 반환, 5단계 E2E 시나리오(`test_scenario.py`) 및 12개 에지 케이스(`test_edge_cases.py`) 전 항목 `PASS`.

### TC-03: Apps Script 코어 9대 모듈 V8 단위 테스트
- **실행 명령 및 사전 조건**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: Node.js/V8 기반 26개 단위 테스트(`tests/test_gas_units.js`) 전 항목 `PASS`.

### TC-04: Google AI Studio 라이브 엔드포인트 통합 검증
- **실행 명령 및 사전 조건**: `python3 test_pipeline.py --live --api-key "<YOUR_GEMINI_API_KEY>"` (사전 조건: 유효한 API Key)
- **기대 결과 (Pass 기준)**: `gemini-4-hydrogen` 텍스트 및 `gemini-nano-banana-2.1` 이미지 엔드포인트 정상 응답 확인 (키 미지정 시 안전하게 `SKIPPED` 처리).

### TC-05: 4대 표준 라벨링 및 자격 증명 비노출 검증
- **실행 명령 및 사전 조건**: `README.md`, `docs/SDD.md` 및 번들 정적 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gws-marketing-content-pipeline`, `env=sample`, `created-by=customer-engineer` 4대 라벨 포함 및 API Key 하드코딩 0건.

---

## 4. 세부 CLI 호출 옵션 및 런타임 진입점 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`test_pipeline.py --dry-run`, `build_bundle.py`, Google Sheets 배포)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그와 진입점은 본 절에서 일괄 관리한다.

### 4.1 번들러 (`build_bundle.py`)
- 실행 진입점: `python3 build_bundle.py` (별도 CLI 인자 없음)
- 동작: `apps-scripts/` 하위 9대 모듈(`Code_Config.js`, `Code_Gemini.js`, `Code_Prompts.js`, `Code_Utils.js`, `Code_Workspace.js`, `Code_Content.js`, `Code_Feedback.js`, `Code_Sidebar.js`, `Code_Menu.js`)을 단일 번들 `bundle_apps_script.js`로 병합하고 `node -c bundle_apps_script.js`로 구문 검증을 수행한다.

### 4.2 로컬 통합 테스트 러너 (`test_pipeline.py`)
실행 진입점: `python3 test_pipeline.py [OPTIONS]`

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (flag) | `False` | API 호출 없이 마케터 5단계 E2E 시나리오 및 LLM 에지 케이스 전수 검증 (기본 권장) |
| `--all` | `bool` (flag) | `False` | 시나리오, 에지 케이스, Apps Script 단위 테스트, 라이브 API(키 유효 시) 전체 종합 검증 |
| `--api-key` | `str` | `""` (`GEMINI_API_KEY`) | Google AI Studio Gemini API Key (`--live` 실행 시 사용) |
| `--edge` | `bool` (flag) | `False` | LLM 비정형 사족 JSON 파싱 및 런타임 가드레일 단위 테스트 실행 (`tests/test_edge_cases.py`) |
| `--gas` | `bool` (flag) | `False` | Node.js/V8 런타임 기반 Apps Script 코어 9대 모듈 단위 테스트 실행 (`tests/test_gas_units.js`) |
| `--live` | `bool` (flag) | `False` | 실제 Google AI Studio REST API 엔드포인트 직접 호출 검증 (`tests/test_live_api.py`) |
| `--scenario` | `bool` (flag) | `False` | 마케터 5단계 E2E 워크플로우 시나리오 모의 검증 실행 (`tests/test_scenario.py`) |

### 4.3 Google Apps Script 브라우저 진입점
- `bootstrap.js`: Google Sheets `확장 프로그램 > Apps Script` 편집기의 `Code.gs`에 등록하는 경량 로더 (`onOpen`, 사이드바 호출 및 GitHub 최신 번들 90KB 청크 캐싱 로드)
- `appsscript.json`: Google Drive, Docs, Forms, Sheets, 외부 REST API(`UrlFetchApp`) OAuth 스코프 선언 매니페스트
- `bundle_apps_script.js`: 9대 코어 모듈 통합 번들 (커스텀 메뉴 `[마케팅 콘텐츠 파이프라인]` 및 사이드바 Step 0~Step 9 핸들러 제공)

### 테스트 및 실전 호출 조합 예시

```bash
# 1. API 호출 없이 가상 시나리오 및 에지 케이스 즉시 검증 (권장)
python3 test_pipeline.py --dry-run

# 2. 9대 Apps Script 모듈을 단일 번들로 병합 및 Node.js 구문 검증
python3 build_bundle.py

# 3. E2E 시나리오, 에지 케이스, Apps Script 단위 테스트 전체 종합 검증
python3 test_pipeline.py --all

# 4. Google AI Studio API Key를 사용한 라이브 텍스트 및 이미지 엔드포인트 검증
python3 test_pipeline.py --live --api-key "<YOUR_GEMINI_API_KEY>"
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경 및 Node.js (V8 런타임, `node -c` 및 `--gas` 단위 테스트용).
- **모의 데이터**: `--dry-run`, `--scenario`, `--edge`, `--gas` 실행 시 내장 모의 캠페인/JSON 페이로드를 사용하여 API Key 및 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 소스 코드, 번들 및 문서 내 실제 API Key 및 PII 잔존 0건.
  - API Key 가용 시 `TC-04` 라이브 엔드포인트 응답 정상 확인.

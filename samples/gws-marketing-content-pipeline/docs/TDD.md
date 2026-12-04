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

# 기술 상세 설계서 (TDD): Google Workspace 마케팅 콘텐츠 파이프라인 (`gws-marketing-content-pipeline`)

본 문서는 `gws-marketing-content-pipeline`의 요구 사항 추적성, 번들러(`build_bundle.py`) 및 로컬 테스트 러너(`test_pipeline.py`)와 Apps Script 진입점 명세, 환경 변수 규격 및 기능 구현 상세(`FR-01`~`FR-27`)를 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md), 시스템 아키텍처와 비기능 규약은 [SDD](SDD.md)를 참조한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (Zero-GCP 인프라 자율성) | **NFR-02** (보안 및 자격 증명 안전성) | **FR-01**, **FR-02** (Zero-GCP 인증 및 작업 공간 시딩) | `Code_Gemini.js`, `Code_Config.js`, `Code_Workspace.js` |
| **BR-02** (명세 주도 기획 및 생성) | **NFR-01**, **NFR-05** (타임아웃 및 비디오 제약 방어) | **FR-03**, **FR-04** (PLAN/SPEC 도출 및 멀티 채널 콘텐츠 생성) | `Code_Content.js`, `Code_Prompts.js` |
| **BR-03** (타깃 AI 페르소나 합성) | **NFR-03** (한글 맞춤법 및 문서 표준) | **FR-05** (타깃 페르소나 패널 맞춤 합성) | `Code_Feedback.js` (`seedDefaultPersonas`) |
| **BR-04** (Google Forms 및 QR 연동) | **NFR-04** (자원 격리 및 무잔재 정리) | **FR-06** (Google Forms 자동 생성 및 QR 바인딩) | `Code_Workspace.js` (`createFeedbackForm`) |
| **BR-05** (HITL 마케터 콘텐츠 보정) | **NFR-03** (한글 맞춤법 및 문서 표준) | **FR-08** (인간 참여형 직접 검토 및 반자율 보정) | `Code_Content.js` (`generateRevisionContent`) |
| **BR-06** (실시간 실행 내역 기록) | **NFR-03** (문서 표준 준수) | **FR-09** (실시간 실행 내역 Plain Sheet 기록) | `Code_Utils.js` (`recordStepResultToSheet`) |
| **BR-07**, **BR-08** (다면 평가 및 VLM 분석) | **NFR-01**, **NFR-05** (타임아웃 및 페이로드 방어) | **FR-07**, **FR-10** (다면 평가 및 VLM 시각 분석) | `Code_Feedback.js` (`generatePersonaFeedbacks`, `analyzeImageFeedbackWithVlm`) |
| **BR-09** (99차 무제한 리비전 루프) | **NFR-06** (AI 코파일럿 톤앤매너) | **FR-11**, **FR-12** (다이나믹 N차 탐지 및 사이드바 안내) | `Code_Sidebar.js`, `Code_Menu.js` |
| **BR-10** (로컬 모듈러 테스트 수이트) | **NFR-07** (절대 경로 저장 보장) | **FR-13** (개발자 사전 검증용 로컬 테스트 러너) | `test_pipeline.py`, `build_bundle.py`, `tests/` |
| **BR-11**~**BR-21** (프롬프트 외부화, 부트스트랩, 코파일럿, SPEC 컴파일) | **NFR-01**, **NFR-06** | **FR-14**~**FR-26** | `Code_Prompts.js`, `bootstrap.js`, `Code_Sidebar.js`, `Code_Content.js` |
| **BR-22** (사내 거버넌스 4대 필수 라벨링) | **NFR-04** (거버넌스 규약) | **FR-27** (4대 필수 표준 라벨링 적용) | `README.md`, `docs/SDD.md` |

---

## 2. CLI 호출 옵션 및 런타임 진입점 상세 명세 (CLI & Entrypoints Reference)

본 프로젝트는 `diagnose.py` 대신 **Apps Script 번들러(`build_bundle.py`)**, **로컬 통합 테스트 러너(`test_pipeline.py`)**, 그리고 **Google Sheets 바인딩 Apps Script 진입점(`bootstrap.js`, `bundle_apps_script.js`, `appsscript.json`)**으로 구성된다.

### 2.1 번들러 (`build_bundle.py`)
- 실행 진입점: `python3 build_bundle.py` (별도 CLI 인자 없음)
- 동작: `apps-scripts/` 하위 9대 모듈(`Code_Config.js`, `Code_Gemini.js`, `Code_Prompts.js`, `Code_Utils.js`, `Code_Workspace.js`, `Code_Content.js`, `Code_Feedback.js`, `Code_Sidebar.js`, `Code_Menu.js`)을 단일 번들 `bundle_apps_script.js`로 병합하고 `node -c bundle_apps_script.js`로 구문 검증(Syntax Check)을 수행한다.

### 2.2 로컬 통합 테스트 러너 (`test_pipeline.py`)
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

### 2.3 Google Apps Script 브라우저 진입점
- `bootstrap.js`: Google Sheets `확장 프로그램 > Apps Script` 편집기의 `Code.gs`에 등록하는 경량 로더 (`onOpen`, 사이드바 호출 및 GitHub 최신 번들 90KB 청크 캐싱 로드)
- `appsscript.json`: Google Drive, Docs, Forms, Sheets, 외부 REST API(`UrlFetchApp`) OAuth 스코프 선언 매니페스트
- `bundle_apps_script.js`: 9대 코어 모듈 통합 번들 (커스텀 메뉴 `[마케팅 콘텐츠 파이프라인]` 및 사이드바 Step 0~Step 9 핸들러 제공)

### 실전 호출 예시

```bash
# 1. API 호출 없이 가상 시나리오 및 에지 케이스 즉시 검증 (권장)
python3 test_pipeline.py --dry-run

# 2. 9대 Apps Script 모듈을 단일 번들로 병합 및 Node.js 구문 검증
python3 build_bundle.py

# 3. E2E 시나리오, 에지 케이스, Apps Script 단위 테스트 전체 종합 검증
python3 test_pipeline.py --all

# 4. Google AI Studio API Key를 사용한 라이브 텍스트 및 이미지 엔드포인트 검증
python3 test_pipeline.py --live --api-key "AIzaSy..."
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 저장소 / 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` (로컬 터미널) | `test_pipeline.py --live` 실행 시 Google AI Studio API 인증 키 | 미지정 시 `--live` 단계를 안전하게 건너뜀 (`SKIPPED`) |
| `UserProperties` (`GEMINI_API_KEY`, Apps Script) | Google Sheets 브라우저 런타임의 사용자별 격리 API Key 저장소 | 미등록 시 사이드바 온보딩 인라인 패널에서 1회 입력 유도 |
| `ScriptProperties` (캠페인 폴더 ID) | 마케터 캠페인 루트 폴더 고유 ID 영구 바인딩 | 미설정 시 현재 Google Sheets 부모 폴더 자동 감지 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자(--api-key) > .env / 환경 변수(GEMINI_API_KEY) > Apps Script UserProperties / ScriptProperties > 실시간 폴더 및 상태 자동 감지 > 결정론적 폴백 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~FR-27)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **Zero-GCP 런타임 및 Google AI Studio API Key 인증** | Google Cloud 프로젝트 생성이나 결제 카드 등록 없이 Google AI Studio API Key(`?key=...`)를 Apps Script `UserProperties`에 1회 등록하여 `generativelanguage.googleapis.com` 엔드포인트를 직접 호출한다. |
| **FR-02** | **BR-01, BR-03, BR-11, BR-13, BR-17** | **Google Drive 작업 폴더, 루트 페르소나 및 9대 프롬프트 Google Docs 자동 시딩** | 초기화(0단계) 실행 시 캠페인 루트 폴더 내에 `prompts/`, `input/`, `output/` 트리를 생성하고 타깃 페르소나(`ai_personas.json`), 9대 프롬프트 Google Docs 및 고객 피드백 설문 폼을 자동 시딩한다. |
| **FR-03** | **BR-02** | **명세 주도 기획서(PLAN) 및 콘텐츠 제작 명세서(SPEC) 자동 도출** | [Step 2 기획서 생성] 실행 시 아이디어 메모를 분석해 PLAN Google Docs를 도출하고 3단계에서 SPEC 명세서로 변환하여 확정한다. |
| **FR-04** | **BR-02** | **멀티 채널 마케팅 콘텐츠(카피, 이미지, 세로 숏폼 영상) 자동 생성** | PLAN 및 SPEC에 따라 `campaign_content` Google Docs, 3개 종횡비 이미지(`00_banner_16x9.png`, `00_poster_9x16.png`, `00_sns_1x1.png`), Veo 기반 9:16 모바일 숏폼 영상(`00_shorts.mp4`)을 생성한다. |
| **FR-05** | **BR-03** | **타깃 AI 페르소나 패널 맞춤 합성 및 동적 갱신** | SPEC 타깃 오디언스 섹션 기반으로 `03_persona_synthesis` 프롬프트를 통해 타깃 페르소나 패널을 온디맨드 합성하고 Hugging Face 데이터셋 연동 정규화를 지원한다. |
| **FR-06** | **BR-04, BR-13** | **Google Forms 자동 생성 및 모바일 QR 코드 바인딩** | 초기화 시 정량 평점, 정성 피드백, 미디어 업로드 문항을 포함한 Google Forms를 동적 생성하고 Google Sheets 응답 탭 및 QuickChart QR 코드를 바인딩한다. |
| **FR-07** | **BR-04, BR-07** | **AI 페르소나 다면 평가 데이터셋(JSON) 및 VLM 비디오 VoC 종합 요약서 도출** | 25인 가상 패널 단일 배치 호출(`callGemini(..., 8192, true)`)로 `ai_persona_feedbacks.json`을 생성하고, `repairTruncatedJsonArray` 자가 치유와 VLM 미디어 분석을 결합해 `feedback_summary` Google Docs를 생성한다. |
| **FR-08** | **BR-05** | **인간 참여형(HITL) 마케터 직접 검토 및 반자율 마케팅 콘텐츠 보정** | `feedback_summary` 또는 사이드바 인라인 상자(`directiveInlineBox`)의 마케터 보정 지침을 `input/fb-xx/마케터 보정 지침`에 저장하고 차기 리비전(`rv-01`~)에 최우선 반영한다. |
| **FR-09** | **BR-06, BR-18** | **실시간 실행 내역(Plain Sheet Style) 기록 및 하이퍼링크 갱신** | 매 단계 완료 시 Google Sheets `실행 내역` 탭에 진행 상태, 소요 시간(초), 소모 토큰, 산출물 하이퍼링크 및 상세 내역을 실시간 기록한다. |
| **FR-10** | **BR-08** | **고객 제출 이미지 VLM 시각 분석 및 수작업 피드백 자료 스캔 엔진** | 25MB 이하 이미지 Base64 인코딩 및 Gemini VLM 시각 분석(`analyzeImageFeedbackWithVlm`)과 `input/{targetRound}/` 내 수작업 자료 동적 스캔(`scanManualFeedbackFiles`)을 지원한다. |
| **FR-11** | **BR-09** | **다이나믹 N차 회차 탐지 및 99차 무제한 피드백 루프** | Google Drive 폴더 트리를 스캔해 최신 회차 번호를 파악하고 실제 산출물 존재 여부를 검증하여 1~99회차 무제한 리비전 루프를 지원한다. |
| **FR-12** | **BR-09** | **화면 가림 모달 팝업 공해 배제 및 정돈된 사이드바 상태 안내 체계** | 시트 중앙 모달 및 토스트 팝업을 배제하고 사이드바 상태 배지(`getPipelineStatus`), AI 코파일럿 대화 버블 및 실행 내역 시트로 상태를 안내한다. |
| **FR-13** | **BR-10** | **개발자 사전 검증용 로컬 모듈러 테스트 수이트** | 배포 번들 경량화를 위해 브라우저 런타임에서 테스트 코드를 배제하고 로컬 터미널용 `test_pipeline.py`와 `tests/` 패키지(시나리오, 에지 케이스, GAS 단위 테스트, 라이브 API)를 제공한다. |
| **FR-14** | **BR-11** | **9대 프롬프트 Google Docs 외부화 및 스마트 캐싱 엔진** | 9대 핵심 프롬프트를 `prompts/` 폴더 내 Google Docs로 시딩하여 마케터 직접 편집을 지원하고 `CacheService`로 고속 캐싱한다. |
| **FR-15** | **BR-12** | **실사용 액션 중심 메뉴 및 선결 가드레일 체계** | 초기화, 설정, 기획, 생성, 평가, 보고서, 보정 메뉴를 자유 호출하되 필수 선결 산출물 누락 시 비차단 알림 카드로 선행 작업을 안내한다. |
| **FR-16** | **BR-13** | **캠페인 작업 공간, 페르소나 및 Google Forms 올인원 세팅 엔진** | 0단계 실행 시 폴더 트리, 페르소나 패널, 9대 프롬프트, Google Forms 및 QR 코드를 일괄 구성하고 아이디어 메모는 1단계로 역할을 분리한다. |
| **FR-17** | **BR-14** | **GitHub Raw 기반 9대 프롬프트 실시간 인출 및 온디맨드 페르소나 합성** | 초기화 시 GitHub Raw 엔드포인트에서 `prompts/*.md` 9종을 실시간 인출해 시딩하고 `data/` 정적 폴더 의존성을 제거한다. |
| **FR-18** | **BR-14** | **경량 자동 갱신 부트스트랩 로더 (Dynamic Bootstrap Loader)** | `bootstrap.js`가 간접 eval 및 90KB 청크 캐싱(`CacheService`)으로 GitHub 최신 번들 엔진을 자동 로드한다. |
| **FR-19** | **BR-15** | **폴더 우선 시작 UX 및 고유 폴더 ID 영구 바인딩 엔진** | Google Sheets 부모 폴더를 자동 감지(`getCampaignFolder`)하고 `ScriptProperties`에 고유 폴더 ID를 영구 바인딩한다. |
| **FR-20** | **BR-16** | **영문 폴더명 원형 보존 및 한글 폴더명 슬러그 자동 변환 (`generateCampaignSlug`)** | 영문 폴더명은 원형을 유지하고 한글 폴더명은 키워드 분석을 통해 표준 영문 슬러그로 변환한다. |
| **FR-21** | **BR-17** | **스마트 자산 무손실 보존 및 결측 리소스 핀포인트 복구 엔진** | 재초기화 시 기존 PLAN, SPEC, 페르소나, 콘텐츠, 설문 폼을 보존하고 누락된 필수 폴더와 프롬프트만 핀포인트 복구한다. |
| **FR-22** | **BR-18, BR-19** | **사이드바 3단 섹션 레이아웃 (Agent-first Architecture)** | 최상단 상태 알림 배지, 중단 AI 코파일럿 대화창, 하단 0~9단계 플랫 파이프라인 로드맵의 3단 구조로 사이드바를 구현한다. |
| **FR-23** | **BR-19** | **사이드바 온보딩 가이드 배너 및 인라인 입력 엔진** | API Key(`apiKeyInlineBox`), 1단계 아이디어(`ideaInlineBox`), 8단계 보정 지침(`directiveInlineBox`)을 모달 없이 사이드바 인라인 패널로 입력 처리한다. |
| **FR-24** | **BR-19** | **실시간 경과 타이머, 회전 스피너 및 스마트 인디케이터** | 실행 중 회전 스피너와 1초 단위 카운트업 타이머(`startTimer`, `stopTimer`)를 표시하고 완료 시 자동 숨김 처리한다. |
| **FR-25** | **BR-20** | **AI 코파일럿 대화창 및 실시간 드라이브 스캔 엔진 (`askPipelineAssistant`)** | 자연어 질의 시 캐시를 우회한 실시간 드라이브 스캔(`getPipelineStatus(true)`)으로 상태를 브리핑하고 1클릭 액션 칩과 결정론적 폴백 답변을 제공한다. |
| **FR-26** | **BR-21** | **자연어 SPEC 기반 미디어 스펙 지능형 컴파일 (`compileMediaSpecFromDocs`)** | SPEC 및 보정 지침에서 비디오 제작 여부(`includeVideo`)와 이미지 종횡비를 분석해 `media_specs.json`을 컴파일하고 `campaign_content` 헤더 표에 반영한다. |
| **FR-27** | **BR-22** | **사내 거버넌스 4대 필수 라벨링 적용** | 연관 GCP 프로젝트 및 클라우드 리소스 연동 시 `managed-by=google-cloud-0-to-1`, `scenario=gws-marketing-content-pipeline`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **번들 산출물 (`bundle_apps_script.js`)**: `python3 build_bundle.py` 실행 시 9대 모듈이 병합되고 `node -c` 구문 검증을 통과해야 한다.
- **테스트 검증 기준**:
  - `python3 test_pipeline.py --dry-run`: 5단계 E2E 시나리오(`tests/test_scenario.py`)와 12개 에지 케이스(`tests/test_edge_cases.py`)가 외부 API 호출 없이 통과(`PASS`)해야 한다.
  - `python3 test_pipeline.py --gas`: Node.js/V8 기반 Apps Script 코어 9대 모듈 26개 단위 테스트(`tests/test_gas_units.js`)가 모두 통과해야 한다.
  - `python3 test_pipeline.py --live --api-key "<KEY>"`: 실제 `gemini-4-hydrogen` 텍스트 및 `gemini-nano-banana-2.1` 이미지 엔드포인트 응답이 정상 반환되는지 검증한다.

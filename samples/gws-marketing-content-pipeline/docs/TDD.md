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

본 문서는 `gws-marketing-content-pipeline`의 기능 요구 사항(`FR-01`~`FR-27`)과 비기능 요구 사항(`NFR-01`~`NFR-07`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 번들러(`build_bundle.py`) 및 로컬 테스트 러너(`test_pipeline.py`) 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 설계와 저장소/환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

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

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **FR-01** (Zero-GCP 런타임 및 API Key 인증) | **TC-01** | `Code_Gemini.js`, `tests/test_gas_units.js`, `tests/test_live_api.py` |
| **FR-02** (Google Drive 작업 폴더 및 9대 프롬프트 시딩) | **TC-02** | `Code_Workspace.js`, `tests/test_gas_units.js` |
| **FR-03** (명세 주도 PLAN 및 SPEC 자동 도출) | **TC-03** | `Code_Content.js`, `tests/test_scenario.py` |
| **FR-04** (멀티 채널 카피, 이미지, 9:16 숏폼 영상 생성) | **TC-04** | `Code_Content.js`, `tests/test_scenario.py`, `tests/test_live_api.py` |
| **FR-05** (타깃 AI 페르소나 패널 맞춤 합성 및 동적 갱신) | **TC-05** | `Code_Feedback.js`, `tests/test_scenario.py` |
| **FR-06** (Google Forms 자동 생성 및 모바일 QR 바인딩) | **TC-06** | `Code_Workspace.js`, `tests/test_gas_units.js` |
| **FR-07** (AI 페르소나 다면 평가 및 VLM 비디오 VoC 요약) | **TC-07** | `Code_Feedback.js`, `tests/test_edge_cases.py` |
| **FR-08** (인간 참여형 HITL 직접 검토 및 반자율 보정) | **TC-08** | `Code_Content.js`, `tests/test_scenario.py` |
| **FR-09** (실시간 실행 내역 Plain Sheet 기록 및 갱신) | **TC-09** | `Code_Utils.js`, `tests/test_gas_units.js` |
| **FR-10** (고객 이미지 VLM 시각 분석 및 수작업 자료 스캔) | **TC-10** | `Code_Feedback.js`, `tests/test_gas_units.js` |
| **FR-11** (다이나믹 N차 회차 탐지 및 99차 무제한 루프) | **TC-11** | `Code_Utils.js`, `tests/test_gas_units.js` |
| **FR-12** (모달 팝업 배제 및 정돈된 사이드바 상태 안내) | **TC-12** | `Code_Sidebar.js`, `Code_Menu.js`, `tests/test_gas_units.js` |
| **FR-13** (개발자 사전 검증용 로컬 모듈러 테스트 수이트) | **TC-13** | `test_pipeline.py`, `build_bundle.py`, `tests/` |
| **FR-14** (9대 프롬프트 Google Docs 외부화 및 스마트 캐싱) | **TC-14** | `Code_Prompts.js`, `tests/test_gas_units.js` |
| **FR-15** (실사용 액션 중심 메뉴 및 선결 가드레일 체계) | **TC-15** | `Code_Menu.js`, `Code_Sidebar.js`, `tests/test_gas_units.js` |
| **FR-16** (캠페인 작업 공간, 페르소나, Forms 올인원 세팅) | **TC-16** | `Code_Workspace.js`, `tests/test_gas_units.js` |
| **FR-17** (GitHub Raw 기반 9대 프롬프트 실시간 인출) | **TC-17** | `Code_Prompts.js`, `tests/test_gas_units.js` |
| **FR-18** (경량 자동 갱신 부트스트랩 로더 및 90KB 청크 캐싱) | **TC-18** | `bootstrap.js`, `build_bundle.py` |
| **FR-19** (폴더 우선 시작 UX 및 고유 폴더 ID 영구 바인딩) | **TC-19** | `Code_Workspace.js`, `tests/test_gas_units.js` |
| **FR-20** (영문 원형 보존 및 한글 슬러그 자동 변환) | **TC-20** | `Code_Utils.js`, `tests/test_gas_units.js` |
| **FR-21** (스마트 자산 무손실 보존 및 결측 핀포인트 복구) | **TC-21** | `Code_Workspace.js`, `tests/test_gas_units.js` |
| **FR-22** (사이드바 3단 섹션 레이아웃) | **TC-22** | `Code_Sidebar.js`, `tests/test_gas_units.js` |
| **FR-23** (사이드바 온보딩 가이드 배너 및 인라인 입력 엔진) | **TC-23** | `Code_Sidebar.js`, `tests/test_gas_units.js` |
| **FR-24** (실시간 경과 타이머, 회전 스피너 및 스마트 표시줄) | **TC-24** | `Code_Sidebar.js`, `tests/test_gas_units.js` |
| **FR-25** (AI 코파일럿 대화창 및 실시간 드라이브 스캔 엔진) | **TC-25** | `Code_Sidebar.js`, `tests/test_gas_units.js` |
| **FR-26** (자연어 SPEC 기반 미디어 스펙 지능형 컴파일) | **TC-26** | `Code_Content.js`, `tests/test_scenario.py`, `tests/test_gas_units.js` |
| **FR-27** (사내 거버넌스 4대 필수 라벨링 적용) | **TC-27** | `README.md`, `docs/SDD.md` |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **NFR-01** (브라우저 실행 성능 및 타임아웃 방어) | **TC-NFR-01** | `Code_Gemini.js`, `tests/test_edge_cases.py` |
| **NFR-02** (보안 및 자격 증명 안전성) | **TC-NFR-02** | `Code_Config.js`, `bundle_apps_script.js` |
| **NFR-03** (한글 맞춤법 복합어 띄어쓰기 및 문서 표준 준수) | **TC-NFR-03** | `prompts/*.md`, `docs/*.md` |
| **NFR-04** (자원 격리 및 원클릭 무잔재 정리) | **TC-NFR-04** | `Code_Workspace.js`, `README.md` |
| **NFR-05** (비디오 처리 제약 방어 및 엔터프라이즈 확장 경로) | **TC-NFR-05** | `Code_Feedback.js`, `tests/test_edge_cases.py` |
| **NFR-06** (AI 코파일럿 대화 톤앤매너 일관성) | **TC-NFR-06** | `Code_Sidebar.js`, `tests/test_gas_units.js` |
| **NFR-07** (리포트 절대 경로 저장 보장) | **TC-NFR-07** | `build_bundle.py`, `test_pipeline.py` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: Zero-GCP 런타임 및 Google AI Studio API Key 인증 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3.11+ 공용 가상 환경, Node.js(V8) 런타임(라이브 호출 시 유효한 `GEMINI_API_KEY` 보유).
- **실행 명령**: `python3 test_pipeline.py --gas` (라이브: `python3 test_pipeline.py --live --api-key "<YOUR_GEMINI_API_KEY>"`)
- **기대 결과 (Pass 기준)**: GCP 프로젝트 의존성 없이 `UserProperties` 키 로드 및 `generativelanguage.googleapis.com` 요청 URL 조립이 통과하며, 키 미지정 라이브 호출 시 안전하게 `SKIPPED` 처리된다.

### TC-02: Google Drive 작업 폴더, 루트 페르소나 및 9대 프롬프트 시딩 검증
- **검증 대상**: `FR-02`
- **사전 조건**: Node.js/V8 Apps Script 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: 초기화 실행 시 캠페인 루트 하위 `prompts/`, `input/`, `output/` 트리와 `ai_personas.json`, 9대 프롬프트 Google Docs 시딩 단위 테스트가 통과한다.

### TC-03: 명세 주도 기획서(PLAN) 및 제작 명세서(SPEC) 도출 검증
- **검증 대상**: `FR-03`
- **사전 조건**: 로컬 Python 3.11+ 환경.
- **실행 명령**: `python3 test_pipeline.py --scenario`
- **기대 결과 (Pass 기준)**: 1단계 아이디어 메모로부터 2단계 PLAN과 3단계 SPEC 문서를 분리 도출하는 시나리오 검증이 종료 코드 0으로 통과한다.

### TC-04: 멀티 채널 마케팅 콘텐츠(카피, 이미지, 9:16 숏폼 영상) 생성 검증
- **검증 대상**: `FR-04`
- **사전 조건**: 로컬 테스트 환경(라이브 검증 시 유효한 `GEMINI_API_KEY` 보유).
- **실행 명령**: `python3 test_pipeline.py --scenario` (라이브: `python3 test_pipeline.py --live --api-key "<YOUR_GEMINI_API_KEY>"`)
- **기대 결과 (Pass 기준)**: `campaign_content` 카피, 3종 종횡비 이미지(`16:9`, `9:16`, `1:1`) 및 `veo-3.1-fast-generate-preview` 9:16 숏폼 영상 생성 파이프라인이 정상 검증된다.

### TC-05: 타깃 AI 페르소나 패널 맞춤 합성 및 동적 갱신 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 로컬 시나리오 및 GAS 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --scenario` 및 `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: SPEC 타깃 오디언스 기반 `03_persona_synthesis` 온디맨드 합성과 외부 데이터셋 스키마 정규화 검증이 통과한다.

### TC-06: Google Forms 자동 생성 및 모바일 QR 코드 바인딩 검증
- **검증 대상**: `FR-06`
- **사전 조건**: Node.js/V8 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: 정량/정성/미디어 문항 포함 Google Forms 생성, 응답 시트 연결 및 QuickChart QR URL 생성 검증이 통과한다.

### TC-07: AI 페르소나 25인 다면 평가, 128d 임베딩 및 JSON 자가 치유 검증
- **검증 대상**: `FR-07`
- **사전 조건**: 로컬 Python 3.11+ 환경.
- **실행 명령**: `python3 test_pipeline.py --edge`
- **기대 결과 (Pass 기준)**: 25인 단일 배치 평가 파싱, `gemini-embedding-001` 128d 임베딩 구조, 잘린 JSON 배열 복원(`repairTruncatedJsonArray`) 및 빈 배열 결정론적 자가 치유 12개 에지 케이스 전 항목이 `PASS`한다.

### TC-08: 인간 참여형(HITL) 마케터 보정 지침 반영 검증
- **검증 대상**: `FR-08`
- **사전 조건**: 로컬 E2E 시나리오 환경.
- **실행 명령**: `python3 test_pipeline.py --scenario`
- **기대 결과 (Pass 기준)**: 마케터 보정 지침이 `input/fb-xx/마케터 보정 지침`에 저장되고 차기 리비전(`rv-01`) 콘텐츠 생성 프롬프트에 최우선 주입된다.

### TC-09: 실시간 실행 내역(Plain Sheet Style) 기록 및 순수 숫자 서식 검증
- **검증 대상**: `FR-09`
- **사전 조건**: Node.js/V8 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: `recordStepResultToSheet` 호출 시 1행 고정 엷은 회색 헤더, 축소 열 너비, 단위 문자 없는 순수 숫자(소요 시간, 소모 토큰) 및 하이퍼링크 기록 검증이 통과한다.

### TC-10: 고객 제출 이미지 VLM 분석 및 수작업 피드백 자료 스캔 검증
- **검증 대상**: `FR-10`
- **사전 조건**: Node.js/V8 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: 25MB 이하 이미지 Base64 VLM 분석(`analyzeImageFeedbackWithVlm`)과 `input/{targetRound}/` 수작업 드롭 파일 감지(`scanManualFeedbackFiles`) 검증이 통과한다.

### TC-11: 다이나믹 N차 회차 탐지 및 99차 무제한 개정 루프 검증
- **검증 대상**: `FR-11`
- **사전 조건**: Node.js/V8 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: `fb-01`~`fb-99`, `rv-00`~`rv-99` 회차 자동 증가, 수기 지정 및 `rv-01` 완료 후 `fb-02` 상태 전이 검증이 통과한다.

### TC-12: 모달/토스트 공해 배제 및 사이드바 상태 안내 체계 검증
- **검증 대상**: `FR-12`
- **사전 조건**: `bundle_apps_script.js` 빌드 완료 및 GAS 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: 시트 가림 모달 다이얼로그 및 토스트 호출 없이 `getPipelineStatus` 배지와 사이드바 상태 안내로 동작함이 확인된다.

### TC-13: 개발자 사전 검증용 로컬 모듈러 테스트 러너 및 번들 동기화 검증
- **검증 대상**: `FR-13`
- **사전 조건**: Python 3.11+ 및 Node.js(V8) 설치 상태.
- **실행 명령**: `python3 build_bundle.py && python3 test_pipeline.py --dry-run`
- **기대 결과 (Pass 기준)**: 9대 모듈 병합 후 `node -c bundle_apps_script.js` 구문 오류 0건이며 `--dry-run`과 단위별 플래그(`--scenario`, `--edge`, `--gas`)가 모두 종료 코드 0으로 완료된다.

### TC-14: 9대 프롬프트 Google Docs 외부화 및 스마트 캐싱 검증
- **검증 대상**: `FR-14`
- **사전 조건**: Node.js/V8 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: `prompts/` 하위 9종 Google Docs 외부 로드와 문서 최종 수정 시각 기반 `CacheService` 캐시 적중/무효화 로직이 통과한다.

### TC-15: 비순차 실사용 액션 중심 메뉴 및 선결 조건 가드레일 검증
- **검증 대상**: `FR-15`
- **사전 조건**: Node.js/V8 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: 선결 산출물(PLAN, 초판 콘텐츠, 평가 JSON) 누락 상태에서 단계 호출 시 크래시나 모달 없이 비차단 가드레일 안내가 반환된다.

### TC-16: 캠페인 작업 공간 올인원 세팅 및 1단계 아이디어 역할 분리 검증
- **검증 대상**: `FR-16`
- **사전 조건**: Node.js/V8 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: 0단계 초기화에서 폴더, 페르소나, 프롬프트, Forms, QR이 생성되되 아이디어 메모는 자동 생성되지 않고 1단계 호출 시에만 생성된다.

### TC-17: GitHub Raw 기반 9대 프롬프트 실시간 인출 검증
- **검증 대상**: `FR-17`
- **사전 조건**: `Code_Prompts.js` 및 `prompts/*.md` 9종 존재.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: `UrlFetchApp` 기반 `prompts/*.md` 9종 인출 경로 매핑과 정적 `data/` 폴더 무의존 상태가 검증된다.

### TC-18: 경량 자동 갱신 부트스트랩 로더 및 90KB 청크 캐싱 검증
- **검증 대상**: `FR-18`
- **사전 조건**: `bootstrap.js` 및 `bundle_apps_script.js` 존재, Node.js 설치 상태.
- **실행 명령**: `python3 build_bundle.py && node -c bootstrap.js`
- **기대 결과 (Pass 기준)**: `bootstrap.js` 구문 오류 0건이며 90KB 단위 청크 분할 캐싱 및 최신 번들 로드 로직이 정상 검증된다.

### TC-19: 폴더 우선 시작(Folder-First UX) 및 고유 폴더 ID 영구 바인딩 검증
- **검증 대상**: `FR-19`
- **사전 조건**: Node.js/V8 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: `getCampaignFolder`가 시트 부모 폴더를 자동 감지해 `ScriptProperties`에 `folder.getId()`를 영구 저장하고 폴더명 변경 후에도 동일 폴더를 추적한다.

### TC-20: 영문 폴더명 원형 보존 및 한글 폴더명 슬러그 자동 변환 검증
- **검증 대상**: `FR-20`
- **사전 조건**: Node.js/V8 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: `generateCampaignSlug`가 영문 폴더명은 원형 유지하고 한글 폴더명은 표준 영문 슬러그(예: `cp-2026-autumn-breeze`)로 변환한다.

### TC-21: 스마트 자산 무손실 보존 및 결측 리소스 핀포인트 복구 검증
- **검증 대상**: `FR-21`
- **사전 조건**: Node.js/V8 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: 재초기화 실행 시 기존 PLAN, SPEC, 콘텐츠, Forms 자산은 무손실 보존하고 삭제된 필수 폴더 및 프롬프트만 선별 복구한다.

### TC-22: 사이드바 3단 섹션 플랫 레이아웃 검증
- **검증 대상**: `FR-22`
- **사전 조건**: `Code_Sidebar.js` 및 `bundle_apps_script.js` 존재.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: 최상단 상태 알림, 중단 AI 코파일럿, 하단 0~9단계 통일 플랫 버튼 로드맵의 3단 HTML/CSS 구조가 정상 렌더링된다.

### TC-23: 사이드바 온보딩 가이드 배너 및 인라인 입력 엔진 검증
- **검증 대상**: `FR-23`
- **사전 조건**: `Code_Sidebar.js` 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: `apiKeyInlineBox`(비밀번호 마스킹), `ideaInlineBox`, `directiveInlineBox` 인라인 패널 이벤트 핸들러가 모달 없이 정상 동작한다.

### TC-24: 실시간 경과 타이머, 회전 스피너 및 스마트 인디케이터 검증
- **검증 대상**: `FR-24`
- **사전 조건**: `Code_Sidebar.js` 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: `startTimer` 및 `stopTimer` 호출에 따라 실행 중 회전 스피너와 초 단위 경과 시간이 표시되고 완료 시 자동 숨김 처리된다.

### TC-25: AI 코파일럿 대화창(`askPipelineAssistant`) 및 실시간 드라이브 스캔 검증
- **검증 대상**: `FR-25`
- **사전 조건**: Node.js/V8 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: 자연어 질의 시 캐시를 우회한 실시간 Drive 스캔(`getPipelineStatus(true)`)으로 현황을 브리핑하고 동적 액션 칩 및 룰 기반 폴백 응답을 반환한다.

### TC-26: 자연어 SPEC 기반 동적 미디어 스펙 컴파일(`compileMediaSpecFromDocs`) 검증
- **검증 대상**: `FR-26`
- **사전 조건**: 로컬 시나리오 및 GAS 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --scenario` 및 `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: SPEC의 '영상 제작 제외' 및 종횡비 지시에 따라 `includeVideo: false`와 대상 비율 목록이 `media_specs.json`으로 컴파일되어 `campaign_content` 요약 표에 반영된다.

### TC-27: 사내 거버넌스 4대 필수 라벨링 적용 검증
- **검증 대상**: `FR-27`
- **사전 조건**: `README.md`, `docs/SDD.md` 존재.
- **실행 명령**: `README.md` 및 `docs/SDD.md` 내 확장 연동 리소스 라벨 규약 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gws-marketing-content-pipeline`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

### TC-NFR-01: 브라우저 실행 성능, 6분 타임아웃 분할 및 지수 백오프 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 로컬 에지 케이스 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --edge`
- **기대 결과 (Pass 기준)**: 10개 독립 단계 분할 구조와 API 호출 429/503 지수 백오프 재시도 로직이 검증된다.

### TC-NFR-02: 사용자 격리 자격 증명 안전성(`UserProperties`) 및 키 비노출 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: `apps-scripts/`, `bundle_apps_script.js`, `docs/` 파일 존재.
- **실행 명령**: 소스 코드, 번들 및 문서 정적 검사
- **기대 결과 (Pass 기준)**: API Key 하드코딩 0건이며 `PropertiesService.getUserProperties()` 격리 볼트만 사용한다.

### TC-NFR-03: 한글 맞춤법 복합어 띄어쓰기 및 문서 표준 준수 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: `prompts/*.md` 및 `docs/{BRD,SDD,TDD}.md` 존재.
- **실행 명령**: 프롬프트 템플릿 및 문서 정적 린트 검사
- **기대 결과 (Pass 기준)**: 이모지 및 중간 점 잔존 0건, 한글 복합 명사 띄어쓰기 및 Bare URL 괄호 병기 표준을 준수한다.

### TC-NFR-04: 자원 격리 및 원클릭 무잔재 정리(Teardown) 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: `Code_Workspace.js` 및 `README.md` 존재.
- **실행 명령**: 생성 경로 격리 구조 및 `README.md` Teardown 섹션 검토
- **기대 결과 (Pass 기준)**: 모든 산출물이 단일 캠페인 루트 폴더 내에 생성되어 해당 폴더 1개 삭제만으로 무잔재 정리가 가능하다.

### TC-NFR-05: 비디오 처리 제약(30MB 이하) 방어 및 엔터프라이즈 확장 안내 검증
- **검증 대상**: `NFR-05`
- **사전 조건**: 로컬 에지 케이스 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --edge`
- **기대 결과 (Pass 기준)**: 30MB 초과 대용량 영상 페이로드 사전 차단과 Google Cloud(Vertex AI / Cloud Run) 엔터프라이즈 확장 안내가 정상 검증된다.

### TC-NFR-06: AI 코파일럿 동료 페어 대화 톤앤매너 일관성 검증
- **검증 대상**: `NFR-06`
- **사전 조건**: `Code_Sidebar.js` 및 GAS 단위 테스트 환경.
- **실행 명령**: `python3 test_pipeline.py --gas`
- **기대 결과 (Pass 기준)**: Gemini 코파일럿 시스템 프롬프트, 웰컴 메시지 및 룰 기반 폴백 답변이 친근하고 전문적인 동료 페어 구어체를 일관되게 유지한다.

### TC-NFR-07: 로컬 테스트 러너 및 번들 스크립트 절대 경로 저장 보장 검증
- **검증 대상**: `NFR-07`
- **사전 조건**: 샘플 디렉터리 외부 작업 디렉터리(예: `/tmp`)에서 실행하는 환경.
- **실행 명령**: `cd /tmp && python3 <SAMPLE_DIR>/build_bundle.py && python3 <SAMPLE_DIR>/test_pipeline.py --dry-run`
- **기대 결과 (Pass 기준)**: 실행 `cwd`(`/tmp`)와 무관하게 `<SAMPLE_DIR>/bundle_apps_script.js` 절대 경로에 번들이 생성되고 테스트가 종료 코드 0으로 통과한다.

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
  - `TC-01`~`TC-27`, `TC-NFR-01`~`TC-NFR-07` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 소스 코드, 번들 및 문서 내 실제 API Key 및 PII 잔존 0건.
  - API Key 가용 시 `TC-01`, `TC-04` 라이브 엔드포인트 응답 정상 확인.

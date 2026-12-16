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

# 시스템 설계서 (SDD): Google Workspace 마케팅 콘텐츠 파이프라인 (`gws-marketing-content-pipeline`)

본 문서는 `gws-marketing-content-pipeline`의 4계층 시스템 런타임 토폴로지, 종단간 제어 시퀀스, Zero-GCP 보안 경계, 브라우저 타임아웃 방어 설계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~`FR-27`) 및 저장소/환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

별도 서버 인프라나 로컬 개발 환경 없이 Google Sheets 사이드바와 Google Apps Script 엔진, Google AI Studio API Key만으로 마케팅 캠페인 기획부터 숏폼 영상 생성 및 AI 페르소나 다면 평가까지 수행하는 4계층 토폴로지다.

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Marketer Interface (사용자 인터페이스)"]
        Marketer["현업 마케터 / 캠페인 기획자"]
        SidebarUI["Google Sheets 전용 사이드바 제어 패널"]
        CustomMenu["스프레드시트 상단 커스텀 메뉴"]
    end

    subgraph Layer2["Layer 2: Security & Credentials Boundary (보안 및 자격 증명)"]
        UserProps["Apps Script UserProperties (사용자별 격리 볼트)"]
        APIKey["Google AI Studio API Key (Zero-GCP 인증)"]
        FormsAccess["Google Forms / 모바일 설문 VoC 보안 수집"]
    end

    subgraph Layer3["Layer 3: Pipeline & Orchestration Runtime (런타임 오케스트레이션)"]
        AppsScriptEngine["Google Apps Script 엔진 (bundle_apps_script.js)"]
        PromptEngine["프롬프트 Google Docs 외부화 및 스마트 캐싱"]
        RevisionController["무제한 리비전(rv-00~rv-99) 순환 제어기"]
    end

    subgraph Layer4["Layer 4: Foundation Models & Drive Assets (모델 및 산출물 저장소)"]
        GeminiFlash["Gemini Flash (기획서/명세서 컴파일, 다면 평가, VLM 분석)"]
        VeoFast["Veo Fast (9:16 모바일 숏폼 세로 영상 생성)"]
        CampaignFolder["Google Drive 캠페인 폴더 (Docs/Sheets/Media 에셋)"]
    end

    Marketer --> SidebarUI
    Marketer --> CustomMenu
    SidebarUI --> AppsScriptEngine
    CustomMenu --> AppsScriptEngine
    AppsScriptEngine --> UserProps
    UserProps --> APIKey
    AppsScriptEngine --> PromptEngine
    AppsScriptEngine --> RevisionController
    AppsScriptEngine --> FormsAccess
    AppsScriptEngine --> GeminiFlash
    AppsScriptEngine --> VeoFast
    GeminiFlash --> CampaignFolder
    VeoFast --> CampaignFolder
    AppsScriptEngine --> CampaignFolder
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

Google Sheets에 바인딩된 Apps Script 엔진을 컨트롤 타워로 삼아 Google Drive, Google Docs, Google Forms 및 Google AI Studio REST API를 조율하는 종단간 실행 흐름이다.

```mermaid
sequenceDiagram
    actor Marketer as 현업 마케터
    participant UI as Google Sheets (사이드바 / 메뉴)
    participant GAS as Apps Script 엔진 (bundle_apps_script.js)
    participant Gemini as Gemini API (Google AI Studio REST)
    participant Drive as Google Drive (캠페인 폴더 & Docs)
    participant Forms as Google Forms (고객 VoC 설문)

    Marketer->>UI: [Step 1~3 기획 및 제작 명세서 도출]
    UI->>GAS: onPlanSpecGeneration()
    GAS->>Gemini: generateContent(아이디어 메모, gemini-4-hydrogen)
    Gemini-->>GAS: PLAN 기획서 및 SPEC 명세서 텍스트
    GAS->>Drive: PLAN / SPEC Google Docs 문서 생성 및 저장

    Marketer->>UI: [Step 4~5 멀티 채널 콘텐츠 생성]
    UI->>GAS: onGenerateContent()
    par 카피라이팅 및 비주얼 생성
        GAS->>Gemini: generateContent(카피/비주얼 콘티)
        Gemini-->>GAS: 카피 텍스트 및 프롬프트
    and 모바일 숏폼 세로 영상 생성
        GAS->>Gemini: generateVideos(veo-3.1-fast-generate-preview)
        Gemini-->>GAS: 9:16 모바일 숏폼 비디오 바이너리
    end
    GAS->>Drive: campaign_content Google Docs 및 00_shorts.mp4 저장

    Marketer->>UI: [Step 6~7 AI 페르소나 다면 평가 및 종합 보고서]
    UI->>GAS: onRunEvaluation()
    GAS->>Gemini: callGemini(타깃 가상 패널 25인 단일 배치 다면 평가)
    Gemini-->>GAS: JSON 평가 데이터셋
    GAS->>Drive: ai_persona_feedbacks.json 및 feedback_summary Google Docs 저장
    GAS->>UI: 실행 내역 탭 갱신 및 링크 카드 활성화
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- **Zero-GCP 브라우저 네이티브 실행**: 비개발자 마케터가 GCP 프로젝트 승인이나 로컬 Python 설정 없이 일상적인 Google Drive와 Google Sheets 안에서 즉시 파이프라인을 구동하도록 Google Apps Script와 Google AI Studio API Key 조합으로 설계한다.
- **9대 모듈 분리 및 경량 부트스트랩**: 유지 보수용 소스는 `apps-scripts/` 하위 9대 모듈로 분리하고, 배포 시 `build_bundle.py`로 단일 번들(`bundle_apps_script.js`)을 생성해 `bootstrap.js`가 90KB 청크 캐싱(`CacheService`)으로 자동 로드한다.
- **향후 엔터프라이즈 확장 경로**: 대규모 브랜드 가이드라인 및 누적 피드백 질의가 수백 페이지로 확장되는 시점에는 Gemini API Context Caching(`POST v1beta/cachedContents`), Vertex AI Search 또는 Agent Platform RAG 연동으로 이관한다.

### 보안 경계 및 복원력 설계
- **사용자 격리 자격 증명 볼트**: Gemini API Key는 코드에 하드코딩하지 않고 `PropertiesService.getUserProperties()`에 사용자별 격리 저장한다.
- **6분 타임아웃 및 30MB 페이로드 방어**: Apps Script 단일 실행 6분 제한과 `UrlFetchApp` 페이로드 한도를 고려해 10개 독립 단계(Step 0~9)로 분할하고, 숏폼 영상은 15~30초(30MB 이하)로 사전 검증한다.
- **LLM 응답 자가 치유(Self-Healing)**: 잘린 JSON 배열 복원기(`repairTruncatedJsonArray`), 결정론적 폴백 엔진(`getDeterministicFallback`) 및 지수 백오프 재시도를 내장한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (브라우저 실행 성능 및 타임아웃 방어)**: Apps Script 단일 실행 제한(6분)을 초과하지 않도록 전체 파이프라인을 10개 독립 단계(Step 0~9)로 분할하고 API 호출 시 지수 백오프 재시도를 적용한다.
- **NFR-02 (보안 및 자격 증명 안전성)**: 사용자 API Key는 코드에 하드코딩하지 않고 Apps Script 사용자별 격리 저장소(`PropertiesService.getUserProperties()`)에 보관한다.
- **NFR-03 (한글 맞춤법 복합어 띄어쓰기 및 문서 표준 준수)**: 모든 생성 문서(PLAN, SPEC, 피드백 보고서, 카피라이팅)와 코드 주석은 한글 복합 명사 띄어쓰기를 준수하고 이모지 및 중간 점을 배제한다.
- **NFR-04 (자원 격리 및 원클릭 무잔재 정리 (Teardown))**: 모든 산출물은 단일 캠페인 루트 폴더 내에 격리 생성되어 해당 폴더 1개만 휴지통으로 이동하면 무잔재 정리가 가능하다.
- **NFR-05 (비디오 처리 제약 방어 및 엔터프라이즈 확장 경로)**: Apps Script 6분 제한 및 `UrlFetchApp` 페이로드 제약을 고려해 15~30초(30MB 이하) 숏폼 영상으로 사전 검증하고, 대용량 장문 영상은 Vertex AI 및 Cloud Run 이관을 안내한다.
- **NFR-06 (AI 코파일럿 대화 톤앤매너 일관성)**: 사이드바 AI 코파일럿 응답 및 룰 기반 폴백 안내는 친근하고 전문적인 동료 페어 구어체를 일관되게 유지한다.
- **NFR-07 (리포트 절대 경로 저장 보장)**: 로컬 테스트 러너 및 번들 스크립트 실행 시 산출물 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 처리한다.

### 거버넌스 및 모델 리전 정책
- **4대 필수 표준 라벨**: 연관 GCP 리소스(Cloud Storage, Vertex AI 등) 확장 연동 시 `managed-by=google-cloud-0-to-1`, `scenario=gws-marketing-content-pipeline`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.
- **기본 모델 정책**: 텍스트 기획 및 평가 기본 모델은 `gemini-4-hydrogen`, 이미지 생성은 `gemini-nano-banana-2.1`, 숏폼 영상은 `veo-3.1-fast-generate-preview`를 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (Zero-GCP 런타임 및 API Key 인증) | **FR-01** (Zero-GCP 런타임 및 API Key 인증) | `Code_Gemini.js`, `Code_Config.js` |
| **BR-02** (작업 폴더 및 핵심 템플릿 자동 시딩) | **FR-02** (Google Drive 작업 폴더 및 9대 프롬프트 시딩) | `Code_Workspace.js` |
| **BR-03** (명세 주도 PLAN 및 SPEC 도출) | **FR-03** (기획서 PLAN 및 제작 명세서 SPEC 자동 도출) | `Code_Content.js`, `Code_Prompts.js` |
| **BR-04** (멀티 채널 마케팅 콘텐츠 자동 생성) | **FR-04** (카피, 이미지, 9:16 숏폼 영상 자동 생성) | `Code_Content.js`, `Code_Gemini.js` |
| **BR-05** (타깃 AI 페르소나 패널 맞춤 합성) | **FR-05** (타깃 AI 페르소나 패널 맞춤 합성 및 동적 갱신) | `Code_Feedback.js` (`seedDefaultPersonas`) |
| **BR-06** (Google Forms 설문 및 모바일 QR 바인딩) | **FR-06** (Google Forms 자동 생성 및 QR 코드 바인딩) | `Code_Workspace.js` (`createFeedbackForm`) |
| **BR-07** (열린 피드백, 128d 임베딩 및 다면 평가) | **FR-07** (AI 페르소나 다면 평가 및 VLM 비디오 VoC 요약) | `Code_Feedback.js` (`generatePersonaFeedbacks`) |
| **BR-08** (HITL 마케터 직접 검토 및 콘텐츠 보정) | **FR-08** (인간 참여형 직접 검토 및 반자율 보정) | `Code_Content.js` (`generateRevisionContent`) |
| **BR-09** (미니멀 실시간 실행 내역 기록 및 접근성) | **FR-09** (실시간 실행 내역 Plain Sheet 기록 및 갱신) | `Code_Utils.js` (`recordStepResultToSheet`) |
| **BR-10** (고객 이미지 VLM 분석 및 수작업 스캔) | **FR-10** (고객 제출 이미지 VLM 분석 및 수작업 스캔 엔진) | `Code_Feedback.js` (`analyzeImageFeedbackWithVlm`, `scanManualFeedbackFiles`) |
| **BR-11** (다이나믹 N차 회차 및 99차 개정 루프) | **FR-11** (다이나믹 N차 회차 탐지 및 99차 무제한 루프) | `Code_Utils.js`, `Code_Content.js` |
| **BR-12** (모달/토스트 배제 및 사이드바 상태 안내) | **FR-12** (모달 팝업 배제 및 정돈된 사이드바 상태 안내) | `Code_Sidebar.js`, `Code_Menu.js` |
| **BR-13** (로컬 에뮬레이션 모듈러 테스트 러너) | **FR-13** (개발자 사전 검증용 로컬 모듈러 테스트 수이트) | `test_pipeline.py`, `build_bundle.py`, `tests/` |
| **BR-14** (9대 프롬프트 Google Docs 외부화 및 캐싱) | **FR-14** (9대 프롬프트 Google Docs 외부화 및 스마트 캐싱) | `Code_Prompts.js` |
| **BR-15** (비순차 액션 메뉴 및 선결 조건 가드레일) | **FR-15** (실사용 액션 중심 메뉴 및 선결 가드레일 체계) | `Code_Menu.js`, `Code_Sidebar.js` |
| **BR-16** (올인원 세팅 및 1단계 아이디어 역할 분리) | **FR-16** (캠페인 작업 공간, 페르소나 및 Forms 올인원 세팅) | `Code_Workspace.js` |
| **BR-17** (GitHub SSOT 9대 프롬프트 실시간 인출) | **FR-17** (GitHub Raw 기반 9대 프롬프트 실시간 인출) | `Code_Prompts.js` |
| **BR-18** (경량 자동 갱신 부트스트랩 로더) | **FR-18** (경량 자동 갱신 부트스트랩 로더 및 90KB 청크 캐싱) | `bootstrap.js`, `build_bundle.py` |
| **BR-19** (폴더 우선 시작 UX 및 폴더 ID 영구 바인딩) | **FR-19** (폴더 우선 시작 UX 및 고유 폴더 ID 영구 바인딩) | `Code_Workspace.js` (`getCampaignFolder`) |
| **BR-20** (영문 원형 보존 및 한글 슬러그 자동 변환) | **FR-20** (영문 폴더명 원형 보존 및 한글 슬러그 변환) | `Code_Utils.js` (`generateCampaignSlug`) |
| **BR-21** (스마트 자산 보존 및 결측 핀포인트 복구) | **FR-21** (스마트 자산 무손실 보존 및 결측 핀포인트 복구) | `Code_Workspace.js` |
| **BR-22** (사이드바 3단 섹션 플랫 레이아웃) | **FR-22** (사이드바 3단 섹션 레이아웃) | `Code_Sidebar.js` |
| **BR-23** (사이드바 온보딩 배너 및 인라인 입력 패널) | **FR-23** (사이드바 온보딩 가이드 배너 및 인라인 입력 엔진) | `Code_Sidebar.js` |
| **BR-24** (실시간 경과 타이머, 회전 스피너 및 표시줄) | **FR-24** (실시간 경과 타이머, 회전 스피너 및 스마트 인디케이터) | `Code_Sidebar.js` |
| **BR-25** (AI 코파일럿 대화창, 실시간 스캔 및 액션 칩) | **FR-25** (AI 코파일럿 대화창 및 실시간 드라이브 스캔 엔진) | `Code_Sidebar.js` (`askPipelineAssistant`) |
| **BR-26** (자연어 SPEC 기반 동적 미디어 스펙 컴파일) | **FR-26** (자연어 SPEC 기반 미디어 스펙 지능형 컴파일) | `Code_Content.js` (`compileMediaSpecFromDocs`) |
| **BR-27** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-27** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `docs/SDD.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (Zero-GCP 런타임 및 API Key 인증) | **NFR-02** (보안 및 자격 증명 안전성) |
| **BR-02** (작업 폴더 및 핵심 템플릿 자동 시딩) | **NFR-04** (자원 격리 및 무잔재 정리) |
| **BR-03** (명세 주도 PLAN 및 SPEC 도출) | **NFR-01**, **NFR-03** (타임아웃 방어, 문서 표준) |
| **BR-04** (멀티 채널 마케팅 콘텐츠 자동 생성) | **NFR-01**, **NFR-05** (타임아웃 및 비디오 제약 방어) |
| **BR-05** (타깃 AI 페르소나 패널 맞춤 합성) | **NFR-03** (한글 맞춤법 및 문서 표준) |
| **BR-06** (Google Forms 설문 및 모바일 QR 바인딩) | **NFR-04** (자원 격리 및 무잔재 정리) |
| **BR-07** (열린 피드백, 128d 임베딩 및 다면 평가) | **NFR-01**, **NFR-05** (타임아웃 및 비디오 제약 방어) |
| **BR-08** (HITL 마케터 직접 검토 및 콘텐츠 보정) | **NFR-03** (한글 맞춤법 및 문서 표준) |
| **BR-09** (미니멀 실시간 실행 내역 기록 및 접근성) | **NFR-03** (한글 맞춤법 및 문서 표준) |
| **BR-10** (고객 이미지 VLM 분석 및 수작업 스캔) | **NFR-05** (비디오 및 미디어 페이로드 방어) |
| **BR-11** (다이나믹 N차 회차 및 99차 개정 루프) | **NFR-01** (브라우저 실행 성능 및 타임아웃 방어) |
| **BR-12** (모달/토스트 배제 및 사이드바 상태 안내) | **NFR-06** (AI 코파일럿 대화 톤앤매너 일관성) |
| **BR-13** (로컬 에뮬레이션 모듈러 테스트 러너) | **NFR-07** (리포트 절대 경로 저장 보장) |
| **BR-14** (9대 프롬프트 Google Docs 외부화 및 캐싱) | **NFR-01** (브라우저 실행 성능 최적화) |
| **BR-15** (비순차 액션 메뉴 및 선결 조건 가드레일) | **NFR-06** (AI 코파일럿 대화 톤앤매너 일관성) |
| **BR-16** (올인원 세팅 및 1단계 아이디어 역할 분리) | **NFR-04** (자원 격리 및 무잔재 정리) |
| **BR-17** (GitHub SSOT 9대 프롬프트 실시간 인출) | **NFR-01** (브라우저 실행 성능 최적화) |
| **BR-18** (경량 자동 갱신 부트스트랩 로더) | **NFR-01** (브라우저 실행 성능 최적화) |
| **BR-19** (폴더 우선 시작 UX 및 폴더 ID 영구 바인딩) | **NFR-04** (자원 격리 및 무잔재 정리) |
| **BR-20** (영문 원형 보존 및 한글 슬러그 자동 변환) | **NFR-03** (한글 맞춤법 및 문서 표준) |
| **BR-21** (스마트 자산 보존 및 결측 핀포인트 복구) | **NFR-04** (자원 격리 및 무잔재 정리) |
| **BR-22** (사이드바 3단 섹션 플랫 레이아웃) | **NFR-06** (AI 코파일럿 대화 톤앤매너 일관성) |
| **BR-23** (사이드바 온보딩 배너 및 인라인 입력 패널) | **NFR-02** (보안 및 자격 증명 안전성) |
| **BR-24** (실시간 경과 타이머, 회전 스피너 및 표시줄) | **NFR-01** (브라우저 실행 성능 및 가시성) |
| **BR-25** (AI 코파일럿 대화창, 실시간 스캔 및 액션 칩) | **NFR-06** (AI 코파일럿 대화 톤앤매너 일관성) |
| **BR-26** (자연어 SPEC 기반 동적 미디어 스펙 컴파일) | **NFR-05** (비디오 처리 제약 방어) |
| **BR-27** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-04** (자원 격리 및 거버넌스 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~FR-27)

### FR-01: Zero-GCP 런타임 및 Google AI Studio API Key 인증
- **연관 BR**: `BR-01`
- **구현 상세**: Google Cloud 프로젝트 생성이나 결제 카드 등록 없이 Google AI Studio API Key(`?key=...`)를 Apps Script `UserProperties`에 1회 등록하여 `generativelanguage.googleapis.com` 엔드포인트를 직접 호출한다.

### FR-02: Google Drive 작업 폴더, 루트 페르소나 및 9대 프롬프트 Google Docs 자동 시딩
- **연관 BR**: `BR-02`
- **구현 상세**: 초기화(0단계) 실행 시 캠페인 루트 폴더 내에 `prompts/`, `input/`, `output/` 트리를 생성하고 타깃 페르소나(`ai_personas.json`), 9대 프롬프트 Google Docs 및 기본 캠페인 구조를 자동 시딩한다.

### FR-03: 명세 주도 기획서(PLAN) 및 콘텐츠 제작 명세서(SPEC) 자동 도출
- **연관 BR**: `BR-03`
- **구현 상세**: [Step 2 기획서 생성] 실행 시 아이디어 메모를 분석해 PLAN Google Docs를 도출하고 3단계에서 SPEC 명세서로 변환하여 확정한다.

### FR-04: 멀티 채널 마케팅 콘텐츠(카피, 이미지, 세로 숏폼 영상) 자동 생성
- **연관 BR**: `BR-04`
- **구현 상세**: PLAN 및 SPEC에 따라 `campaign_content` Google Docs, 3개 종횡비 이미지(`00_banner_16x9.png`, `00_poster_9x16.png`, `00_sns_1x1.png`), Veo 기반 9:16 모바일 숏폼 영상(`00_shorts.mp4`)을 생성한다.

### FR-05: 타깃 AI 페르소나 패널 맞춤 합성 및 동적 갱신
- **연관 BR**: `BR-05`
- **구현 상세**: SPEC 타깃 오디언스 섹션 기반으로 `03_persona_synthesis` 프롬프트를 통해 타깃 페르소나 패널을 온디맨드 합성하고 Hugging Face 데이터셋 연동 정규화를 지원한다.

### FR-06: Google Forms 자동 생성 및 모바일 QR 코드 바인딩
- **연관 BR**: `BR-06`
- **구현 상세**: 초기화 시 정량 평점, 정성 피드백, 미디어 업로드 문항을 포함한 Google Forms를 동적 생성하고 Google Sheets 응답 탭 및 QuickChart QR 코드를 바인딩한다.

### FR-07: AI 페르소나 다면 평가 데이터셋(JSON) 및 VLM 비디오 VoC 종합 요약서 도출
- **연관 BR**: `BR-07`
- **구현 상세**: 25인 가상 패널 단일 배치 호출(`callGemini(..., 8192, true)`)과 `gemini-embedding-001` 128차원 MRL 임베딩으로 `ai_persona_feedbacks.json`을 생성하고, `repairTruncatedJsonArray` 자가 치유와 VLM 미디어 분석을 결합해 `feedback_summary` Google Docs를 생성한다.

### FR-08: 인간 참여형(HITL) 마케터 직접 검토 및 반자율 마케팅 콘텐츠 보정
- **연관 BR**: `BR-08`
- **구현 상세**: `feedback_summary` 또는 사이드바 인라인 상자(`directiveInlineBox`)의 마케터 보정 지침을 `input/fb-xx/마케터 보정 지침`에 저장하고 차기 리비전(`rv-01`~)에 최우선 반영한다.

### FR-09: 실시간 실행 내역(Plain Sheet Style) 기록 및 하이퍼링크 갱신
- **연관 BR**: `BR-09`
- **구현 상세**: 매 단계 완료 시 Google Sheets `실행 내역` 탭에 1행 고정 엷은 회색 헤더, 축소 열 너비, 단위 문자 없는 순수 숫자(소요 시간, 소모 토큰) 및 산출물 하이퍼링크를 실시간 기록한다.

### FR-10: 고객 제출 이미지 VLM 시각 분석 및 수작업 피드백 자료 스캔 엔진
- **연관 BR**: `BR-10`
- **구현 상세**: 25MB 이하 이미지 Base64 인코딩 및 Gemini VLM 시각 분석(`analyzeImageFeedbackWithVlm`)과 `input/{targetRound}/` 내 수작업 자료 동적 스캔(`scanManualFeedbackFiles`)을 지원한다.

### FR-11: 다이나믹 N차 회차 탐지 및 99차 무제한 피드백 루프
- **연관 BR**: `BR-11`
- **구현 상세**: Google Drive 폴더 트리를 스캔해 최신 회차 번호를 파악하고 실제 산출물 존재 여부를 검증하여 `fb-01`~`fb-99`, `rv-00`~`rv-99` 무제한 리비전 루프를 지원한다.

### FR-12: 화면 가림 모달 팝업 공해 배제 및 정돈된 사이드바 상태 안내 체계
- **연관 BR**: `BR-12`
- **구현 상세**: 시트 중앙 모달 및 토스트 팝업을 배제하고 사이드바 상태 배지(`getPipelineStatus`), AI 코파일럿 대화 버블 및 실행 내역 시트로 상태를 안내한다.

### FR-13: 개발자 사전 검증용 로컬 모듈러 테스트 수이트
- **연관 BR**: `BR-13`
- **구현 상세**: 배포 번들 경량화를 위해 브라우저 런타임에서 테스트 코드를 배제하고 로컬 터미널용 `test_pipeline.py`와 `tests/` 패키지(시나리오, 에지 케이스, GAS 단위 테스트, 라이브 API)를 제공한다.

### FR-14: 9대 프롬프트 Google Docs 외부화 및 스마트 캐싱 엔진
- **연관 BR**: `BR-14`
- **구현 상세**: 9대 핵심 프롬프트를 `prompts/` 폴더 내 Google Docs로 시딩하여 마케터 직접 편집을 지원하고 `CacheService` 최종 수정 시각 기반 고속 캐싱을 적용한다.

### FR-15: 실사용 액션 중심 메뉴 및 선결 가드레일 체계
- **연관 BR**: `BR-15`
- **구현 상세**: 초기화, 설정, 기획, 생성, 평가, 보고서, 보정 메뉴를 비순차 자유 호출하되 필수 선결 산출물 누락 시 비차단 알림 카드로 선행 작업을 안내한다.

### FR-16: 캠페인 작업 공간, 페르소나 및 Google Forms 올인원 세팅 엔진
- **연관 BR**: `BR-16`
- **구현 상세**: 0단계 실행 시 폴더 트리, 페르소나 패널, 9대 프롬프트, Google Forms 및 QR 코드를 일괄 구성하고 원천 아이디어 메모 생성은 1단계로 역할을 분리한다.

### FR-17: GitHub Raw 기반 9대 프롬프트 실시간 인출 및 온디맨드 페르소나 합성
- **연관 BR**: `BR-17`
- **구현 상세**: 초기화 시 GitHub Raw 엔드포인트에서 `prompts/*.md` 9종을 실시간 인출해 시딩하고 `data/` 정적 폴더 의존성을 제거한다.

### FR-18: 경량 자동 갱신 부트스트랩 로더 (Dynamic Bootstrap Loader)
- **연관 BR**: `BR-18`
- **구현 상세**: `bootstrap.js`가 간접 eval 및 90KB 청크 캐싱(`CacheService`)으로 GitHub 최신 번들 엔진을 자동 로드한다.

### FR-19: 폴더 우선 시작 UX 및 고유 폴더 ID 영구 바인딩 엔진
- **연관 BR**: `BR-19`
- **구현 상세**: Google Sheets 부모 폴더를 자동 감지(`getCampaignFolder`)하고 `ScriptProperties`에 고유 폴더 ID를 영구 바인딩한다.

### FR-20: 영문 폴더명 원형 보존 및 한글 폴더명 슬러그 자동 변환 (`generateCampaignSlug`)
- **연관 BR**: `BR-20`
- **구현 상세**: 영문 폴더명은 원형을 유지하고 한글 폴더명은 키워드 분석을 통해 표준 영문 슬러그로 변환한다.

### FR-21: 스마트 자산 무손실 보존 및 결측 리소스 핀포인트 복구 엔진
- **연관 BR**: `BR-21`
- **구현 상세**: 재초기화 시 기존 PLAN, SPEC, 페르소나, 콘텐츠, 설문 폼을 보존하고 누락된 필수 폴더와 프롬프트만 핀포인트 복구한다.

### FR-22: 사이드바 3단 섹션 레이아웃 (Agent-first Architecture)
- **연관 BR**: `BR-22`
- **구현 상세**: 최상단 상태 알림 배지, 중단 AI 코파일럿 대화창, 하단 0~9단계 플랫 파이프라인 로드맵의 3단 구조로 사이드바를 구현한다.

### FR-23: 사이드바 온보딩 가이드 배너 및 인라인 입력 엔진
- **연관 BR**: `BR-23`
- **구현 상세**: API Key(`apiKeyInlineBox`), 1단계 아이디어(`ideaInlineBox`), 8단계 보정 지침(`directiveInlineBox`)을 모달 없이 사이드바 인라인 패널로 입력 처리한다.

### FR-24: 실시간 경과 타이머, 회전 스피너 및 스마트 인디케이터
- **연관 BR**: `BR-24`
- **구현 상세**: 실행 중 회전 스피너와 1초 단위 카운트업 타이머(`startTimer`, `stopTimer`)를 표시하고 완료 시 자동 숨김 처리한다.

### FR-25: AI 코파일럿 대화창 및 실시간 드라이브 스캔 엔진 (`askPipelineAssistant`)
- **연관 BR**: `BR-25`
- **구현 상세**: 자연어 질의 시 캐시를 우회한 실시간 드라이브 스캔(`getPipelineStatus(true)`)으로 상태를 브리핑하고 1클릭 액션 칩과 결정론적 폴백 답변을 제공한다.

### FR-26: 자연어 SPEC 기반 미디어 스펙 지능형 컴파일 (`compileMediaSpecFromDocs`)
- **연관 BR**: `BR-26`
- **구현 상세**: SPEC 및 보정 지침에서 비디오 제작 여부(`includeVideo`)와 이미지 종횡비를 분석해 `media_specs.json`을 컴파일하고 `campaign_content` 헤더 표에 반영한다.

### FR-27: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-27`
- **구현 상세**: 연관 GCP 프로젝트 및 클라우드 리소스 연동 시 `managed-by=google-cloud-0-to-1`, `scenario=gws-marketing-content-pipeline`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 저장소 폴백 규격 (Environment Variables & Properties Fallback)

| 저장소 / 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` (로컬 터미널) | `test_pipeline.py --live` 실행 시 Google AI Studio API 인증 키 | 미지정 시 `--live` 단계를 안전하게 건너뜀 (`SKIPPED`) |
| `UserProperties` (`GEMINI_API_KEY`, Apps Script) | Google Sheets 브라우저 런타임의 사용자별 격리 API Key 저장소 | 미등록 시 사이드바 온보딩 인라인 패널에서 1회 입력 유도 |
| `ScriptProperties` (캠페인 폴더 ID) | 마케터 캠페인 루트 폴더 고유 ID 영구 바인딩 | 미설정 시 현재 Google Sheets 부모 폴더 자동 감지 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자(--api-key) > .env / 환경 변수(GEMINI_API_KEY) > Apps Script UserProperties / ScriptProperties > 실시간 폴더 및 상태 자동 감지 > 결정론적 폴백 기본값`

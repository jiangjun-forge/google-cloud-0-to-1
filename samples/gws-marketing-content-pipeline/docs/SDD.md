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

본 문서는 `gws-marketing-content-pipeline`의 4계층 시스템 런타임 토폴로지, 종단간 제어 시퀀스, Zero-GCP 보안 경계, 브라우저 타임아웃 방어 설계 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md), 상세 CLI 및 테스트 러너 옵션과 기능 명세는 [TDD](TDD.md)를 참조한다.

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

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **브라우저 실행 성능 및 타임아웃 방어** | Apps Script 단일 실행 제한(6분)을 초과하지 않도록 전체 파이프라인을 10개 독립 단계(Step 0~9)로 분할하고 API 호출 시 지수 백오프 재시도를 적용한다. |
| **NFR-02** | **보안 및 자격 증명 안전성** | 사용자 API Key는 코드에 하드코딩하지 않고 Apps Script 사용자별 격리 저장소(`PropertiesService.getUserProperties()`)에 보관한다. |
| **NFR-03** | **한글 맞춤법 복합어 띄어쓰기 및 문서 표준 준수** | 모든 생성 문서(PLAN, SPEC, 피드백 보고서, 카피라이팅)와 코드 주석은 한글 복합 명사 띄어쓰기를 준수하고 이모지 및 중간 점을 배제한다. |
| **NFR-04** | **자원 격리 및 원클릭 무잔재 정리 (Teardown)** | 모든 산출물은 단일 캠페인 루트 폴더 내에 격리 생성되어 해당 폴더 1개만 휴지통으로 이동하면 무잔재 정리가 가능하다. |
| **NFR-05** | **비디오 처리 제약 방어 및 엔터프라이즈 확장 경로** | Apps Script 6분 제한 및 `UrlFetchApp` 페이로드 제약을 고려해 15~30초(30MB 이하) 숏폼 영상으로 사전 검증하고, 대용량 장문 영상은 Vertex AI 및 Cloud Run 이관을 안내한다. |
| **NFR-06** | **AI 코파일럿 대화 톤앤매너 일관성** | 사이드바 AI 코파일럿 응답 및 룰 기반 폴백 안내는 친근하고 전문적인 동료 페어 구어체를 일관되게 유지한다. |
| **NFR-07** | **리포트 절대 경로 저장 보장** | 로컬 테스트 러너 및 번들 스크립트 실행 시 산출물 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 처리한다. |

### 거버넌스 및 모델 리전 정책
- **4대 필수 표준 라벨**: 연관 GCP 리소스(Cloud Storage, Vertex AI 등) 확장 연동 시 `managed-by=google-cloud-0-to-1`, `scenario=gws-marketing-content-pipeline`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.
- **기본 모델 정책**: 텍스트 기획 및 평가 기본 모델은 `gemini-4-hydrogen`, 이미지 생성은 `gemini-nano-banana-2.1`, 숏폼 영상은 `veo-3.1-fast-generate-preview`를 적용한다.

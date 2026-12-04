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

# 구형 Gemini SDK 탐색 및 신규 SDK 마이그레이션 진단기 (gemini-legacy-sdk-scanner)

소스 코드 내 구형 Gemini SDK(`google.generativeai` 또는 `vertexai.generative_models`) 호출 부위를 정적 탐색하고 최신 Google 공식 통일 SDK인 `google-genai`로의 마이그레이션 가이드를 1분 만에 제공하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] **구형 라이브러리 지원 중단 대비**: `google-generativeai` 지원 종료에 따라 신규 통일 SDK로 사전 전환이 필요한 경우
- [ ] **통일 클라이언트 전환**: Google AI Studio와 Vertex AI 환경으로 분파된 코드를 `google-genai` 단일 클라이언트로 일원화하고자 할 때
- [ ] **레거시 코드 자가 감사**: 프로젝트 내 Python(`.py`), 쉘(`.sh`), Jupyter Notebook(`.ipynb`) 전반의 구형 SDK 호출 위치를 전수 조사하고자 할 때

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
[데모 실행] --dry-run 모드가 활성화되어 가상 분석 결과를 시뮬레이션한다.
========================================================================
[진단 결과] 구형 Gemini SDK 코드 정적 진단 리포트
========================================================================
검출된 구형 SDK 사용 파일: 2건 (총 5개 라인)
[파일: app/services/chat_bot.py]
  - [1행] 구형 AI Studio SDK 임포트: import google.generativeai as genai
  - [5행] 구형 AI Studio 설정 함수: genai.configure(api_key=...)
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 코드베이스 정적 진단
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`-p`/`--path`, `--project` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 권한 항목 | 요구 조건 | 비고 |
| :--- | :--- | :--- |
| **Google Cloud IAM 권한** | 필요 없음 (Zero IAM) | 순수 로컬 또는 Cloud Shell 환경 정적 진단 도구 |
| **로컬 환경 권한** | 소스 코드 읽기 권한 | 스캔 대상 프로젝트 디렉터리 접근 권한 |

- **패키지 전환**:
  ```bash
  pip uninstall -y google-generativeai && pip install google-genai
  ```
- **코드 전환 핵심**: `import google.generativeai as genai` -> `from google import genai`, `client = genai.Client()`, `client.models.generate_content(model="gemini-4-hydrogen", contents="...")`
- **Google GenAI SDK 공식 문서**: 최신 통일 SDK 가이드 확인 ( https://googleapis.github.io/python-genai/ )
- **필수 4대 라벨 플래그**: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-legacy-sdk-scanner,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 도입 배경, 성공 지표 및 비즈니스 요구 사항(BR-01~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 정적 분석 토폴로지, 스캔 시퀀스, 보안 경계 및 NFR 규약
- [기술 상세 설계서 (TDD)](docs/TDD.md): 전체 CLI 옵션 명세, 환경 변수 폴백, 기능 구현(FR-01~) 및 검증 기준

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 소스 코드 정적 분석기이므로 클라우드 상에 생성되는 리소스가 없으며 별도의 자원 정리 작업이 필요하지 않다.

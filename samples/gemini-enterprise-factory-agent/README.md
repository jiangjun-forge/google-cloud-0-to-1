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

# Gemini Enterprise In-Chat Factory: 노코드 에이전트 벌크 팩토리 모듈 (gemini-enterprise-factory-agent)

`Gemini Enterprise In-Chat Factory`의 노코드 에이전트 벌크 생성 모듈이다. 정적 카탈로그에 의존하지 않고 실시간 BigQuery 사용 로그, 사내 제공 문서 및 API 스펙, 실시간 Google Search Grounding 3대 소스에서 원하는 수량(`N`개)의 노코드 에이전트를 중복 없이 일괄 합성하여 사내 갤러리(`/r/agents`)에 즉시 노출(`ALL_USERS`, 선택 시 `--private`) 배치로 등록한다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 본 모듈 도입 대상이다:
- [ ] **중앙 IT/인프라팀의 에이전트 제작 병목**: 현업 부서마다 맞춤형 에이전트 제작 요청이 집중되어 수작업 지침 구성에 운영 공수가 마비된 경우
- [ ] **비개발자 임직원의 백지 증후군(Blank Canvas Syndrome)**: 일반 직원이 빈 프롬프트 창에서 지침(Instructions), 가드레일, 업무 절차를 직접 작성하기 어려운 경우
- [ ] **임직원 GCP IAM 권한 부여 불가**: 일반 직원에게 Google Cloud 콘솔이나 프로젝트 편집자 권한을 부여하지 않고 에이전트를 자급자족해야 하는 경우
- [ ] **에이전트 지침 품질 편차**: 부서별 프롬프트 품질과 추천 질문(Starter Prompts) 형식이 통일되지 않은 경우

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
===========================================================================
  Gemini Enterprise 노코드 에이전트 팩토리 (gemini-enterprise-factory-agent)
===========================================================================
[*] 활성 프로젝트    : sample-project-id | 리전: global | GE App: sample-ge-app-id
[*] 실행 모드        : 가상 실행 (--dry-run)
[단계 1/4] 대행 서비스 계정(ge-agent-factory-sa) IAM 권한 진단: PASS (Simulated)
[단계 2/4] 메타 에이전트 및 등록 도구(create_ge_nocode_agent) 구성 완료
[단계 3/4] 5대 골든 지침 및 스타터 프롬프트 합성 완료 (No-Training & PII 보호)
[성공] 마크다운 진단 보고서가 저장되었습니다: report.md
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 실행
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--source`, `--count`, `--private`, `--cleanup-batch` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 부여 대상 | 용도 |
| :--- | :--- | :--- |
| `roles/discoveryengine.editor` | 대행 서비스 계정 (`ge-agent-factory-sa`) | 노코드 에이전트 생성, 수정 및 사내 갤러리 등록 대행 |
| `roles/viewer` | 관리자 실행 계정 | 프로젝트 리소스 및 IAM 정책 조회 |
| 권한 불필요 (Zero IAM) | 일반 현업 임직원 | Gemini Enterprise app 웹 포털 로그인 외 GCP 권한 불필요 |

- **사내 갤러리 즉시 노출**: 생성된 에이전트는 `adkAgentDefinition` 규격으로 즉시 활성화(`ENABLED`) 및 전사 공유(`ALL_USERS`) 상태로 등록된다.
- **Gemini Enterprise 에이전트 목록 콘솔**: 등록 에이전트 조회 및 관리 ( https://console.cloud.google.com/gemini-enterprise/locations/global/engines )
- **Gemini Enterprise 웹 포털**: 사내 임직원 대화형 포털 접속 ( https://gemini.google.com )
- **IAM 및 관리자 콘솔**: 대행 서비스 계정 역할 확인 ( https://console.cloud.google.com/iam-admin/iam )
- **필수 4대 라벨 플래그**: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-agent,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 도입 배경, 성공 지표 및 비즈니스 요구 사항(BR-01~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, 2-Tier 인증 보안 경계 및 NFR 규약
- [기술 상세 설계서 (TDD)](docs/TDD.md): 전체 CLI 옵션 명세, 환경 변수 폴백, 기능 구현(FR-01~) 및 검증 기준

---

## 5. 리소스 정리 (Teardown) 안내

1. **대행 서비스 계정 삭제**:
   ```bash
   gcloud iam service-accounts delete ge-agent-factory-sa@${PROJECT_ID}.iam.gserviceaccount.com --quiet
   ```
2. **Gemini Enterprise app 등록 에이전트 삭제**:
   - Gemini Enterprise 에이전트 목록 콘솔 ( https://console.cloud.google.com/gemini-enterprise/locations/global/engines )에서 대상 앱의 `Agents` 목록으로 이동해 테스트 에이전트를 삭제한다.

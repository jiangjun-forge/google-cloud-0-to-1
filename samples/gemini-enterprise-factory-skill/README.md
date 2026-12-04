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

# Gemini Enterprise In-Chat Factory: 사내 스킬 벌크 팩토리 모듈 (gemini-enterprise-factory-skill)

`Gemini Enterprise In-Chat Factory`의 사내 업무 스킬 벌크 생성 모듈이다. 정적 카탈로그에 의존하지 않고 실시간 BigQuery 사용 로그, 사내 제공 문서 및 API 스펙, 실시간 Google Search Grounding 3대 소스(선택 시 공개 GitHub 스킬 저장소)에서 원하는 수량(`N`개)의 `SKILL.md` 및 `skillAgentDefinition`을 중복 없이 일괄 합성하여 `/r/skills`에 즉시 노출(`ALL_USERS`, 선택 시 `--private`) 배치 등록한다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

Gemini Enterprise app 도입 후 현업에서 아래 상황이 발생한다면 본 모듈 적용 대상이다:
- [ ] **반복 업무 프롬프트 매번 재입력**: 주간 보고서 작성, 회의록 요약, 경비 규정 검토 등 자주 쓰는 절차를 매번 새로 입력하는 경우
- [ ] **팀 내 검증된 노하우 공유 한계**: 유용한 업무 프롬프트와 체크리스트를 부서원이나 전사 임직원이 `/스킬명`으로 바로 호출하기 어려운 경우
- [ ] **비개발자 임직원의 `SKILL.md` 작성 부담**: 일반 현업 담당자가 지침 구조, 트리거 조건, 출력 양식을 규격에 맞춰 작성하기 어려운 경우
- [ ] **GE App `/r/skills` 카탈로그 빠른 확충 필요**: 도입 직후 실무에 투입할 표준 업무 스킬을 단시간 내 일괄 등록해야 하는 경우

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
  Gemini Enterprise 사내 스킬 팩토리 (gemini-enterprise-factory-skill)
===========================================================================
[*] 활성 프로젝트    : sample-project-id | 리전: global | GE App: sample-ge-app-id
[*] 실행 모드        : 가상 실행 (--dry-run)
  [1] Agent Engine 프로비저닝 시뮬레이션: .../reasoningEngines/simulated-skill-factory-engine
  [2] GE App 사내 갤러리(/r/agents, /r/skills) 전사 공유(ALL_USERS) 등록 명세 검증 완료
[성공] 마크다운 진단 보고서가 저장되었습니다: report.md
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 프로비저닝
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--source`, `--count`, `--repo-url`, `--private`, `--cleanup-batch` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 부여 대상 | 용도 |
| :--- | :--- | :--- |
| `roles/aiplatform.user` | 배포 실행 계정 | Agent Engine 런타임 프로비저닝 및 모델 호출 |
| `roles/discoveryengine.editor` | 배포 실행 계정 / 팩토리 런타임 | 팩토리 등록 및 `skillAgentDefinition` 생성 |
| 권한 불필요 (Zero IAM) | 일반 현업 임직원 | Gemini Enterprise app 웹 포털 외 GCP 권한 불필요 |

- **Gemini Enterprise 웹 포털**: 사내 갤러리(`/r/agents`, `/r/skills`) 확인 및 호출 ( https://gemini.google.com )
- **Gemini Enterprise 관리자 콘솔**: 등록된 스킬 및 에이전트 관리 ( https://console.cloud.google.com/gemini-enterprise/locations/global/engines )
- **Agent Platform Runtimes 콘솔**: 배포된 Agent Engine 런타임 확인 ( https://console.cloud.google.com/agent-platform/runtimes )
- **필수 4대 라벨 플래그**: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-skill,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 도입 배경, 성공 지표 및 비즈니스 요구 사항(BR-01~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, 2-Tier 인증 보안 경계 및 NFR 규약
- [기술 상세 설계서 (TDD)](docs/TDD.md): 전체 CLI 옵션 명세, 환경 변수 폴백, 기능 구현(FR-01~) 및 검증 기준

---

## 5. 리소스 정리 (Teardown) 안내

1. **Gemini Enterprise app 등록 스킬 및 팩토리 삭제**:
   - Gemini Enterprise 관리자 콘솔 ( https://console.cloud.google.com/gemini-enterprise/locations/global/engines )에서 등록된 팩토리 에이전트 또는 테스트 스킬을 선택하여 삭제한다.
2. **대행 서비스 계정 삭제 (생성한 경우)**:
   ```bash
   gcloud iam service-accounts delete ge-skill-invoker-sa@${PROJECT_ID}.iam.gserviceaccount.com --quiet
   ```

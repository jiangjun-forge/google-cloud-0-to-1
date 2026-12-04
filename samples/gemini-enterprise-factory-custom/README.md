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

# Gemini Enterprise In-Chat Factory: 하이코드 커스텀 팩토리 모듈 (gemini-enterprise-factory-custom)

`Gemini Enterprise In-Chat Factory`의 하이코드 커스텀 에이전트 배포 모듈이다. 정적 카탈로그에 의존하지 않고 사내 BigQuery나 레거시 API 연동 요구 사항, OpenAPI 스펙, 또는 GitHub 저장소 URL을 입력하면 ADK 기반 하이코드 에이전트 합성, Agent Engine 프로비저닝, `batch-id` 격리 기반 `/r/agents` 사내 갤러리 등록까지 일괄 처리한다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 Gemini Enterprise app 환경에서 아래 요구가 있을 때 본 모듈을 사용한다:
- [ ] **노코드 에이전트 한계**: 사내 BigQuery 질의, 복합 로직, MCP 연동 등 Python 하이코드(High-code) 에이전트가 필요한 경우
- [ ] **반복 패키징 부담**: 새 에이전트마다 ADK 래핑, Agent Engine 빌드, `adkAgentDefinition` 등록을 매번 CLI로 수동 처리하는 경우
- [ ] **GitHub 저장소 기반 원클릭 배포 필요**: 사내 저장소 URL만으로 빌드와 사내 갤러리(`/r/agents`) 등록을 대화창에서 바로 끝내고 싶은 경우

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
  Gemini Enterprise 커스텀 에이전트 팩토리 (gemini-enterprise-factory-custom)
===========================================================================
[*] 활성 프로젝트    : sample-project-id | 리전: us-central1 | GE App: sample-ge-app-id
[*] 실행 모드        : 가상 실행 (--dry-run)
  [1] Agent Engine 프로비저닝 시뮬레이션: .../reasoningEngines/simulated-custom-factory-engine
  [2] 장착 도구: deploy_enterprise_agent_tool, check_deployment_status_tool, list_deployed_agents_tool
  [3] GE App 사내 갤러리(/r/agents) 전사 공유(ALL_USERS) 등록 명세 검증 완료
[성공] 마크다운 진단 보고서가 저장되었습니다: report.md
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 배포
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--repo`, `--scaffold`, `--write-files`, `--deploy-curated` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 부여 대상 | 용도 |
| :--- | :--- | :--- |
| `roles/aiplatform.admin` | Reasoning Engine P4SA | 하위 Agent Engine 런타임 자율 프로비저닝 |
| `roles/storage.admin` | Reasoning Engine P4SA | 패키지 아티팩트(`.pkl`, `requirements.txt`) Cloud Storage 스테이징 |
| `roles/aiplatform.user` | 배포 실행 계정 / SA | Agent Engine 프로비저닝 및 Gemini 모델 추론 |
| `roles/discoveryengine.editor` | 배포 실행 계정 / SA | Gemini Enterprise app 사내 갤러리 등록 |

- **사내 갤러리 즉시 노출**: 생성된 커스텀 에이전트는 `adkAgentDefinition` 규격으로 즉시 활성화(`ENABLED`) 및 전사 공유(`ALL_USERS`) 상태로 등록된다.
- **Gemini Enterprise 에이전트 목록 콘솔**: 등록 에이전트 조회 및 관리 ( https://console.cloud.google.com/gemini-enterprise/locations/global/engines )
- **Agent Platform Runtimes 콘솔**: Agent Engine 인스턴스 상태 확인 ( https://console.cloud.google.com/agent-platform/runtimes )
- **Gemini Enterprise 웹 포털**: 사내 갤러리 접속 및 실행 ( https://gemini.google.com )
- **필수 4대 라벨 플래그**: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-custom,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 도입 배경, 성공 지표 및 비즈니스 요구 사항(BR-01~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, `ResilientAdkApp` 직렬화 및 2-Tier 인증 보안 경계
- [기술 상세 설계서 (TDD)](docs/TDD.md): 전체 CLI 옵션 명세, 환경 변수 폴백, 기능 구현(FR-01~) 및 검증 기준

---

## 5. 리소스 정리 (Teardown) 안내

1. **Agent Engine 삭제**:
   ```bash
   curl -X DELETE -H "Authorization: Bearer $(gcloud auth print-access-token)" \
     "https://us-central1-aiplatform.googleapis.com/v1/projects/${PROJECT_ID}/locations/us-central1/reasoningEngines/<ENGINE_ID>?force=true"
   ```
2. **GE App 사내 갤러리 등록 해제**:
   ```bash
   curl -X DELETE -H "Authorization: Bearer $(gcloud auth print-access-token)" \
     "https://discoveryengine.googleapis.com/v1alpha/projects/${PROJECT_ID}/locations/global/collections/default_collection/engines/${GE_APP_ID}/assistants/default_assistant/agents/<AGENT_ID>"
   ```
3. **서비스 계정 삭제**:
   ```bash
   gcloud iam service-accounts delete custom-agent-sa@${PROJECT_ID}.iam.gserviceaccount.com --quiet
   ```

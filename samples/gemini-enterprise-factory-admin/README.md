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

# Gemini Enterprise 어드민 및 배치 거버넌스 모듈 (`gemini-enterprise-factory-admin`)

사내 IT 어드민과 운영 담당자가 Gemini Enterprise app의 벌크 배치(`batch-id`) 일괄 검증, 승격(`ALL_USERS`), 회수, 실시간 커넥터 동기화/ACL 헬스체크, 30/60일 미사용 ROI 감사 및 BigQuery 사용량 텔레메트리 분석을 통합 수행하는 어드민 전담 거버넌스 모듈이다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] **에이전트 및 스킬 스프롤 정리 필요**: 테스트 에이전트, 60일 이상 미호출 좀비 에이전트, 퇴사자 고아 에이전트를 조건별로 일괄 비활성화(`DISABLED`)하거나 공유 범위(`ALL_USERS`/`PRIVATE`)를 조정해야 한다.
- [ ] **데이터 커넥터 및 에이전트 현황 통합 조회**: Gemini Enterprise app에 등록된 에이전트, 스킬, 연결된 Data Store 상태와 관리 콘솔 링크를 한 번에 확인해야 한다.
- [ ] **사용량 텔레메트리 SQL 및 로그 싱크 부재**: 부서별/계정별 토큰 소비량 톱 10, 429 할당량 초과 패턴, 60일 미사용 자산을 조회하는 BigQuery 감사 SQL과 로그 싱크 가이드가 필요하다.
- [ ] **콘솔 메뉴 탐색 부담**: Agent Platform, Discovery Engine, BigQuery, Log Router 관리 페이지를 딥링크로 즉시 이동해야 한다.

---

## 2. 빠른 시작 (Quickstart)

1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```
```text
Gemini Enterprise 어드민 거버넌스 모듈 (gemini-enterprise-factory-admin)
[*] 활성 프로젝트: sample-project-id | 리전: global | 대상 GE App ID: sample-ge-app-id
--> [가상 실행 모드 (--dry-run)] 실제 배포 없이 프로비저닝 명세를 시뮬레이션한다.
  [1] Agent Engine 프로비저닝 시뮬레이션 완료
  [2] GE App 사내 갤러리(/r/agents) 전사 공유(ALL_USERS) 등록 명세 검증 완료
[성공] 마크다운 진단 보고서가 저장되었다: report.md
```

2) 사내 환경 대화형 설정 (선택 사항)
```bash
python diagnose.py --config
```

3) 실제 사내 인프라 실시간 진단 및 프로비저닝
```bash
python diagnose.py
```

기본 실행 모드 외의 세부 CLI 호출 옵션 및 테스트 케이스는 [테스트 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 용도 |
| :--- | :--- |
| `roles/discoveryengine.admin` | Gemini Enterprise app 등록 에이전트, 데이터 저장소 조회 및 배치 제어 |
| `roles/aiplatform.user` | Agent Engine 프로비저닝 및 사내 어드민 에이전트 런타임 실행 |
| `roles/logging.configWriter` | 감사 로그 BigQuery 로그 라우터 싱크(Log Sink) 구성 |
| `roles/bigquery.dataViewer` | BigQuery 감사 데이터셋 토큰 소비량 및 미사용 에이전트 SQL 조회 |

- Agent Platform Runtimes 콘솔 ( https://console.cloud.google.com/agent-platform/runtimes )
- Gemini Enterprise 에이전트 목록 콘솔 ( https://console.cloud.google.com/gemini-enterprise/locations/global/engines )
- Cloud Logging 로그 라우터 콘솔 ( https://console.cloud.google.com/logs/router )
- BigQuery 감사 로그 분석 콘솔 ( https://console.cloud.google.com/bigquery )
- 어드민 관리 리소스(BigQuery 데이터세트, 서비스 계정 등) 생성 시 4대 표준 라벨 필수 적용:
```bash
--labels=managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-admin,env=sample,created-by=customer-engineer
```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스, `BR -> FR/NFR` 매핑, 기능 및 비기능 설계, 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 진단 및 배포 검증 완료 후 테스트용 Agent Engine 인스턴스나 등록된 에이전트를 정리하려면 아래 명령을 수행한다:
```bash
# 1. Agent Engine 삭제
curl -X DELETE -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  "https://us-central1-aiplatform.googleapis.com/v1/projects/${PROJECT_ID}/locations/us-central1/reasoningEngines/<ENGINE_ID>?force=true"

# 2. Gemini Enterprise app 사내 갤러리 등록 해제
curl -X DELETE -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  "https://discoveryengine.googleapis.com/v1alpha/projects/${PROJECT_ID}/locations/global/collections/default_collection/engines/${GE_APP_ID}/assistants/default_assistant/agents/<AGENT_ID>"
```

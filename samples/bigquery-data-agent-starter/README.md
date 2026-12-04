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

# BigQuery Conversational Analytics Data Agent 45분 완성 스타터 가이드 (Standalone & Optional Gemini Enterprise app)

45분 핸즈온 워크숍 내에 명령어 한 줄(`--setup-demo`)로 BigQuery 스몰셋 데이터셋(`cymbal_gold`)과 실데이터를 자동 구축하고, 구글 1P 완전 관리형 런타임(GDA `dataAgents` REST API)으로 데이터 에이전트를 프로비저닝하여 BigQuery Studio 단독(Standalone) 또는 A2A 규격 기반 Gemini Enterprise app 직결 연동을 완주하는 워크숍 스타터 키트다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

워크숍이나 사내 PoC에서 아래 요구 사항이 발생한다면 즉시 활용 대상이다:
- [ ] 45분 내외의 짧은 핸즈온 세션 동안 BigQuery 데이터 준비부터 BigQuery Data Agent 생성 및 자연어 질의응답까지 막힘 없이 완주해야 한다.
- [ ] 별도의 컨테이너 빌드나 유휴 VM 비용 없이 구글 관리형 GDA `dataAgents` REST API로 CLI 원클릭 에이전트 프로비저닝이 필요하다.
- [ ] BigQuery Studio 단독(Standalone) 활용 부서와 Gemini Enterprise app 전사 갤러리 연동 조직을 단일 키트로 지원해야 한다.
- [ ] GCP 과금 및 권한 부여 전에 가상 실행(`--dry-run`)으로 전체 SQL DDL/DML, 시스템 지침, A2A Agent Card 명세를 사전 검토하고자 한다.

---

## 2. 빠른 시작 (Quickstart)

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
========================================================================================
 [BigQuery Data Agent 45분 완성 스몰셋 핸즈온 스타터 키트 (Standalone & Optional GE app)]
========================================================================================
 - 대상 프로젝트 : sample-project-id (프로젝트 번호: 123456789012)
 - BigQuery 리전 : asia-northeast3 (데이터셋: cymbal_gold)
 - GDA 런타임   : global (에이전트 이름: cymbal-retail-data-agent)
 - GE App 엔진  : omni-retail-ge-app
 - 실행 모드     : 가상 모의 실행 (--dry-run)
----------------------------------------------------------------------------------------
 [45분 핸즈온 워크숍 역할 분담 타임라인 (GDA 완전 관리형 골든 아키텍처)]
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단 및 실행
```bash
python diagnose.py
```

단계별 실행 플래그(`--setup-demo`, `--deploy-agent`, `--register-ge-app`, `--all` 등) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 워크숍 실행 최소 IAM 권한

| 역할 (Role) | 권한 (Permission) | 용도 |
| :--- | :--- | :--- |
| `roles/bigquery.dataEditor` | `bigquery.datasets.create`, `bigquery.tables.create` | `--setup-demo` 실행 시 `cymbal_gold` 4개 테이블 및 시맨틱 뷰 생성 |
| `roles/bigquery.jobUser` | `bigquery.jobs.create` | BigQuery 쿼리 실행 및 Data Agent 시맨틱 뷰 조회 |
| `roles/geminidataanalytics.dataAgentCreator` | `geminidataanalytics.dataAgents.create` | 구글 1P 관리형 GDA `dataAgents` REST API 에이전트 생성 |
| `roles/discoveryengine.admin` | `discoveryengine.engines.update`, `discoveryengine.agents.create` | 선택 사항: A2A Agent Card를 Gemini Enterprise app 사내 갤러리에 등록 |

### 주요 조치 및 관리 콘솔
- **BigQuery Studio 콘솔**: 스몰셋 데이터셋 및 Standalone Data Agent 질의 ( https://console.cloud.google.com/bigquery )
- **리소스 생성 4대 필수 라벨**: 실습 데이터셋, 테이블, 뷰 및 GDA 리소스 생성 시 아래 라벨을 필수로 주입한다.
  ```bash
  --labels=managed-by=google-cloud-0-to-1,scenario=bigquery-data-agent-starter,env=sample,created-by=customer-engineer
  ```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스 다이어그램, 설계 원리 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

45분 핸즈온 실습 종료 후 불필요한 클라우드 과금을 예방하기 위해 아래 명령어로 스몰셋 데이터셋과 GDA Data Agent를 일괄 삭제한다:

```bash
python diagnose.py --teardown
```

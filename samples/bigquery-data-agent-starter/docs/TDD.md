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

# 기술 상세 설계서 (TDD): BigQuery Conversational Analytics Data Agent 45분 완성 스타터 키트

본 문서는 `bigquery-data-agent-starter`의 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 규격, 기능적 기술 요구 사항(`FR-01`~`FR-09`) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 4계층 런타임 토폴로지, 시퀀스 다이어그램 및 비기능 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (스몰셋 데이터셋 자동 구성) | **NFR-01**, **NFR-03** | **FR-01**, **FR-02** (설정 탐색 및 BigQuery DDL/DML 구축) | `diagnose.py` (`resolve_config`, `setup_smallset_demo`) |
| **BR-02** (시맨틱 골드 뷰 생성) | **NFR-02** (PII 배제 가명) | **FR-02** (표준 비즈니스 수식 내장 뷰 생성) | `diagnose.py` (`setup_smallset_demo`) |
| **BR-03** (GDA dataAgents 자동 프로비저닝) | **NFR-03** (코드 독립성) | **FR-03** (GDA dataAgents REST API 호출) | `diagnose.py` (`create_gda_data_agent`, `--deploy-agent`) |
| **BR-04** (A2A Agent Card 표준 규격 도출) | **NFR-03** (코드 독립성) | **FR-04** (A2A 표준 메타데이터 매니페스트 합성) | `diagnose.py` (`build_a2a_agent_card`) |
| **BR-05** (Gemini Enterprise app 직결 연동) | **NFR-03** (코드 독립성) | **FR-05** (Discovery Engine 사내 갤러리 등록) | `diagnose.py` (`register_agent_to_ge_app_api`, `--register-ge-app`) |
| **BR-06** (콘솔 UI 수동 등록 보조 가이드) | **NFR-01** (모의 실행 지원) | **FR-06** (System Instructions 가이드 출력) | `diagnose.py` (`export_data_agent_config`) |
| **BR-07**, **BR-08** (올인원 배포 및 골든 프롬프트) | **NFR-01**, **NFR-02** | **FR-07** (워크숍 타임라인 및 골든 프롬프트 3선 출력) | `diagnose.py` (`print_workshop_guide_and_prompts`, `--all`) |
| **BR-09** (원클릭 리소스 정리) | **NFR-04** (FinOps 추적성) | **FR-08** (실습 자원 일괄 삭제) | `diagnose.py` (`teardown_demo_environment`, `--teardown`) |
| **BR-10** (자원 거버넌스 라벨링) | **NFR-04** (FinOps 추적성) | **FR-09** (사내 4대 필수 라벨링 주입) | `diagnose.py` (`inject_mandatory_labels`), `README.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 GCP API 호출 없이 가상 모의 실행으로 45분 워크숍 가이드, SQL 및 지침 구성을 출력한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 대상 Google Cloud 프로젝트 ID를 지정한다. |
| `--agent-card` | `bool` (플래그) | `False` | A2A Agent Card 표준 규격 JSON 파일(`a2a_agent_card.json`)을 단독 생성한다. |
| `--agent-config` | `bool` (플래그) | `False` | BigQuery Studio 콘솔 UI 수동 입력용 System Instructions 및 Verified Queries를 출력한다. |
| `--agent-name` | `str` | `cymbal-retail-data-agent` | BigQuery Data Agent 리소스 이름을 지정한다. |
| `--all` | `bool` (플래그) | `False` | Step 1(스몰셋 구축) + Step 2(GDA 에이전트 배포) + Step 3(GE App 직결 연동)을 일괄 자동 실행한다. |
| `-d`, `--dataset` | `str` | `cymbal_gold` | 스몰셋 BigQuery 데이터셋 ID를 지정한다. |
| `--deploy-agent`, `--deploy` | `bool` (플래그) | `False` | 구글 완전 관리형 GDA `dataAgents` REST API로 데이터 에이전트를 자동 생성하고 A2A 규격을 저장한다. |
| `--gda-location` | `str` | `global` | GDA 런타임 호출 리전을 지정한다. |
| `--ge-app-id` | `str` | `GE_APP_ID` (선택) | 등록할 Gemini Enterprise app 인스턴스 ID를 지정한다. |
| `-l`, `--location` | `str` | `asia-northeast3` | BigQuery 데이터셋 리전을 지정한다. |
| `--project-number` | `str` | 자동 조회 | Google Cloud 프로젝트 번호를 명시한다. |
| `--query` | `str` | `None` | 대화창에 입력할 자연어 질문을 미리 테스트한다. |
| `--register-ge-app` | `bool` (플래그) | `False` | Discovery Engine REST API를 통해 Gemini Enterprise app 사내 갤러리에 직결 등록한다. |
| `--setup-demo` | `bool` (플래그) | `False` | BigQuery에 `cymbal_gold` 스몰셋 테이블 4개, 실데이터, 시맨틱 뷰 1개를 원클릭 구축한다. |
| `--teardown` | `bool` (플래그) | `False` | 실습 완료 후 생성된 BigQuery 스몰셋 데이터셋 및 GDA Data Agent를 삭제한다. |

### 실전 호출 예시

```bash
# 1. 가상 모의 실행으로 전체 45분 워크숍 가이드 및 SQL/A2A 명세 사전 확인
python diagnose.py --dry-run

# 2. BigQuery 스몰셋 구축 후 1P 관리형 GDA 에이전트 원클릭 배포
python diagnose.py --setup-demo --deploy-agent -p my-workshop-project -l asia-northeast3

# 3. 스몰셋 구축, GDA 배포, Gemini Enterprise app 사내 갤러리 등록까지 일괄 실행
python diagnose.py --all --ge-app-id omni-retail-ge-app

# 4. 실습 종료 후 생성된 BigQuery 데이터셋 및 Data Agent 일괄 정리
python diagnose.py --teardown
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `PROJECT_NUMBER` | Google Cloud 프로젝트 번호 | `gcloud projects describe` 자동 조회 (가상 실행 시 `123456789012`) |
| `BQ_DATASET_ID` | 스몰셋 BigQuery 데이터셋 ID | 기본값 `cymbal_gold` 적용 |
| `LOCATION` | BigQuery 데이터셋 배포 리전 | 기본값 `asia-northeast3` 적용 |
| `GDA_LOCATION` | GDA `dataAgents` API 호출 리전 | 기본값 `global` 적용 |
| `DATA_AGENT_NAME` | 생성할 BigQuery Data Agent 이름 | 기본값 `cymbal-retail-data-agent` 적용 |
| `GE_APP_ID` | 직결 연동할 Gemini Enterprise app ID | 미지정 시 Standalone(BigQuery Studio) 전용 모드로 동작 |

모든 설정 값은 다음 5단계 계층형 우선순위에 따라 해석한다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 구현 모듈 | 상세 기술 설계 명세 |
| :--- | :--- | :--- |
| **FR-01** | `resolve_config` | CLI 인자, `.env`, `gcloud config get-value project`, `gcloud projects describe`를 순차 탐색하고 설정을 확정한다. |
| **FR-02** | `setup_smallset_demo` | `cymbal_gold` 데이터셋 내에 4개 테이블 DDL, 샘플 데이터 `INSERT INTO`, `v_cymbal_retail_semantic` 뷰 SQL을 BigQuery API로 실행한다. |
| **FR-03** | `create_gda_data_agent` | GDA REST API(`geminidataanalytics.googleapis.com/v1beta`)를 호출하여 `stagingContext` 및 `publishedContext`에 시스템 지침, 테이블 참조, 검증된 쿼리 3쌍을 주입하고 LRO를 대기한다. |
| **FR-04** | `build_a2a_agent_card` | A2UI, `starter_prompts`, `full_history_when_stateless` 확장을 포함하는 A2A Agent Card 표준 규격을 빌드하고 `a2a_agent_card.json`으로 저장한다. |
| **FR-05** | `register_agent_to_ge_app_api` | Discovery Engine REST API(`discoveryengine.googleapis.com/v1alpha`)를 호출하여 GE App 엔진에 A2A 에이전트를 직결 등록하고, 실패 시 콘솔 UI 수동 등록 가이드를 제공한다. |
| **FR-06** | `export_data_agent_config` | 콘솔 UI 수동 생성을 위한 System Instructions와 Verified Queries를 출력한다. |
| **FR-07** | `print_workshop_guide_and_prompts` | 45분 워크숍 타임라인과 골든 프롬프트 3선의 자연어 질문, 기대 SQL, 샘플 응답 행을 출력한다. |
| **FR-08** | `teardown_demo_environment` | `--teardown` 실행 시 BigQuery 데이터셋과 GDA Data Agent 리소스를 안전하게 삭제한다. |
| **FR-09** | `inject_mandatory_labels` | 데이터셋, 테이블, 뷰, GDA 리소스 생성 시 4대 표준 라벨을 누락 없이 주입한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물**: 45분 워크숍 종합 리포트(`report.md`), A2A 표준 에이전트 카드(`a2a_agent_card.json`).
- **검증 명령어**:
  - `python diagnose.py --help`: 17개 CLI 옵션 및 기본값 정상 출력 확인.
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 및 `report.md` 갱신 확인.

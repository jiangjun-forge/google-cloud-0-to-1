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

# 테스트 설계서 (TDD): BigQuery Conversational Analytics Data Agent 45분 완성 스타터 키트

본 문서는 `bigquery-data-agent-starter`의 기능 요구 사항(`FR-01`~`FR-11`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-11`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-11`)은 `TC-01`~`TC-11`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-04`)은 `TC-NFR-01`~`TC-NFR-04`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 BigQuery/GDA/Discovery Engine 호출 없이 스몰셋 4개 테이블 DDL/DML, 시맨틱 뷰, GDA 페이로드, A2A Agent Card, GE App 등록 페이로드, 콘솔 지침 및 `report.md` 생성을 각각 독립 단언한다.
- **Standalone 및 GE App 선택 연동 경계 검증**: `GE_APP_ID` 미지정 시 Standalone 모드 동작, 지정 시 A2A 직결 연동 페이로드 생성 및 4대 표준 라벨 주입을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (계층형 환경 설정 탐색 및 프로젝트 번호 자동 조회) | **TC-01** | CLI 인자, `.env`, `gcloud` 폴백 및 프로젝트 번호 해석 검증 |
| **FR-02** (`cymbal_gold` 4개 원천 테이블 DDL/DML 구축) | **TC-02** | `--setup-demo` 4개 원천 테이블 DDL 및 실데이터 DML 생성 검증 |
| **FR-03** (`v_cymbal_retail_semantic` 시맨틱 골드 뷰 생성) | **TC-03** | 순매출 및 결품 커버 시간 수식 내장 시맨틱 뷰 SQL 생성 검증 |
| **FR-04** (GDA `dataAgents` REST API 원클릭 프로비저닝) | **TC-04** | `--deploy-agent` GDA `dataAgents` 요청 페이로드 구성 검증 |
| **FR-05** (`a2a_agent_card.json` A2A 표준 규격 빌드) | **TC-05** | `--agent-card` A2UI 및 `starter_prompts` 포함 JSON 생성 검증 |
| **FR-06** (Discovery Engine 사내 갤러리 직결 등록) | **TC-06** | `--register-ge-app` `a2aAgentDefinition` 등록 경로 시뮬레이션 검증 |
| **FR-07** (BigQuery Studio 수동 등록 지침 및 쿼리 출력) | **TC-07** | `--agent-config` System Instructions 및 Verified Queries 출력 검증 |
| **FR-08** (`--all` Step 1~3 순차 일괄 배포 오케스트레이션) | **TC-08** | `--all` 3단계 순차 일괄 시뮬레이션 흐름 검증 |
| **FR-09** (45분 타임라인, 골든 프롬프트 3선 및 `report.md` 출력) | **TC-09** | 45분 워크숍 타임라인, 골든 프롬프트 3선 및 `report.md` 생성 검증 |
| **FR-10** (`--teardown` 실습 데이터셋 및 Data Agent 일괄 삭제) | **TC-10** | `--dry-run --teardown` 비파괴 정리 계획 출력 경로 검증 |
| **FR-11** (생성 리소스 및 가이드 내 4대 표준 라벨 주입) | **TC-11** | 데이터셋, 테이블, 뷰, GDA 명령어 내 4대 표준 라벨 포함 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (외부 호출 없는 결정론적 가상 실행) | **TC-NFR-01** | GCP 인증 없이 `--dry-run` 1초 이내 종료 코드 `0` 완주 검증 |
| **NFR-02** (실환경 프로젝트 ID 및 PII 비식별화) | **TC-NFR-02** | `sample-project-id`, `cymbal_gold` 가명 유지 및 PII 0건 검증 |
| **NFR-03** (단일 폴더 자체 완결성) | **TC-NFR-03** | `--help` 17개 옵션 출력 및 외부 샘플 무의존 단독 실행 검증 |
| **NFR-04** (리전 배치 표준 준수) | **TC-NFR-04** | BigQuery `asia-northeast3` 및 GDA 런타임 `global` 기본값 반영 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 환경 설정 및 프로젝트 번호 해석 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -p custom-workshop-id --project-number 123456789012`
- **기대 결과 (Pass 기준)**: 지정된 프로젝트 ID 및 프로젝트 번호가 `.env`/`gcloud` 기본값을 정상 오버라이드해 출력에 반영된다.

### TC-02: `cymbal_gold` 4개 원천 테이블 DDL/DML 시뮬레이션 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --setup-demo`
- **기대 결과 (Pass 기준)**: `pos_transactions_gold`, `gold_inventory_reconciliation_ledger`, `pos_anomaly_alerts`, `historical_transactional_data` 4개 테이블 DDL 및 DML이 출력된다.

### TC-03: 시맨틱 골드 뷰(`v_cymbal_retail_semantic`) 생성 SQL 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --setup-demo`
- **기대 결과 (Pass 기준)**: 순매출 및 결품 커버 시간(`SAFE_DIVIDE`) 수식이 포함된 `v_cymbal_retail_semantic` 뷰 DDL이 출력된다.

### TC-04: GDA `dataAgents` REST API 프로비저닝 페이로드 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --deploy-agent`
- **기대 결과 (Pass 기준)**: `geminidataanalytics.googleapis.com/v1beta` `dataAgents` 요청 페이로드(`stagingContext`, `publishedContext`, 검증 쿼리 3쌍)가 정상 출력된다.

### TC-05: A2A Agent Card(`a2a_agent_card.json`) 규격 생성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --agent-card`
- **기대 결과 (Pass 기준)**: A2UI, `starter_prompts`, `full_history_when_stateless` 확장을 포함한 `a2a_agent_card.json` 규격이 정상 생성된다.

### TC-06: Gemini Enterprise app 사내 갤러리 직결 등록 시뮬레이션 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --register-ge-app --ge-app-id sample-ge-app`
- **기대 결과 (Pass 기준)**: Discovery Engine API `a2aAgentDefinition` 직결 등록 페이로드 및 콘솔 폴백 안내가 오류 없이 출력된다.

### TC-07: BigQuery Studio 수동 등록용 지침 및 검증 쿼리 출력 검증
- **검증 대상**: `FR-07`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --agent-config`
- **기대 결과 (Pass 기준)**: 콘솔 UI 수동 입력용 System Instructions와 Verified Queries가 누락 없이 출력된다.

### TC-08: 올인원(`--all`) 3단계 순차 일괄 배포 시뮬레이션 검증
- **검증 대상**: `FR-08`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --all --ge-app-id sample-ge-app`
- **기대 결과 (Pass 기준)**: Step 1(스몰셋 구축), Step 2(GDA 배포), Step 3(GE App 등록) 시뮬레이션이 순차 완료되며 종료 코드 `0`을 반환한다.

### TC-09: 45분 워크숍 타임라인, 골든 프롬프트 3선 및 `report.md` 생성 검증
- **검증 대상**: `FR-09`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 확인
- **기대 결과 (Pass 기준)**: 45분 타임라인과 골든 프롬프트 3선의 질의 및 기대 SQL이 담긴 `report.md`가 자동 생성(덮어쓰기)된다.

### TC-10: 원클릭 실습 리소스 정리(`--teardown`) 시뮬레이션 검증
- **검증 대상**: `FR-10`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --teardown`
- **기대 결과 (Pass 기준)**: 실제 클라우드 자원을 삭제하지 않고 `cymbal_gold` 데이터셋 및 GDA Data Agent 정리 절차가 종료 코드 `0`으로 출력된다.

### TC-11: 4대 표준 리소스 라벨링 주입 검증
- **검증 대상**: `FR-11`
- **사전 조건**: **TC-09** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=bigquery-data-agent-starter`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 누락 없이 포함된다.

### TC-NFR-01: 외부 호출 없는 결정론적 가상 실행 성능 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 미구성 또는 오프라인 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 이내에 종료 코드 `0`으로 완료된다.

### TC-NFR-02: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: **TC-05** 및 **TC-09** 선행 완료
- **실행 명령**: `report.md` 및 `a2a_agent_card.json` 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id`, `cymbal_gold` 가명이 유지되며 실환경 프로젝트 ID 및 PII가 0건임을 확인한다.

### TC-NFR-03: 단일 폴더 자체 완결성 및 CLI 옵션 계약 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 타 샘플 의존성 없이 종료 코드 `0`으로 실행되며 17개 CLI 옵션 및 기본값이 정상 출력된다.

### TC-NFR-04: BigQuery 서울 리전 및 GDA 글로벌 리전 배치 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -l asia-northeast3 --gda-location global`
- **기대 결과 (Pass 기준)**: BigQuery 데이터셋은 `asia-northeast3`, GDA 런타임 엔드포인트는 `global`로 정확히 출력된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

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

### 테스트 조합 호출 예시

```bash
# 1. BigQuery 스몰셋 구축 후 1P 관리형 GDA 에이전트 원클릭 배포
python diagnose.py --setup-demo --deploy-agent -p my-workshop-project -l asia-northeast3

# 2. 스몰셋 구축, GDA 배포, Gemini Enterprise app 사내 갤러리 등록까지 일괄 실행
python diagnose.py --all --ge-app-id omni-retail-ge-app

# 3. 실습 종료 후 생성된 BigQuery 데이터셋 및 Data Agent 일괄 정리
python diagnose.py --teardown
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 프로젝트 번호(`123456789012`), 스몰셋(`cymbal_gold`)을 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-11** 및 **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 및 `a2a_agent_card.json`에 실환경 프로젝트 ID 및 PII 0건 확인.
  3. 4대 표준 라벨(`managed-by=google-cloud-0-to-1,scenario=bigquery-data-agent-starter`) 누락 없음.

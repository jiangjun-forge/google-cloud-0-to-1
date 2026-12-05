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

본 문서는 `bigquery-data-agent-starter`의 기능 요구 사항(`FR-01`~`FR-09`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 17개 CLI 플래그(`--setup-demo`, `--deploy-agent`, `--register-ge-app`, `--all`, `--agent-card`, `--agent-config`, `--teardown` 등) 파싱을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 BigQuery/GDA/Discovery Engine 호출 없이 45분 타임라인, SQL DDL/DML, GDA 페이로드, A2A Agent Card 및 `report.md` 생성을 1초 이내에 검증한다.
- **Standalone 및 GE App 선택 연동 경계 검증**: `GE_APP_ID` 미지정 시 Standalone 모드 동작, 지정 시 A2A 직결 연동 페이로드 생성 및 4대 표준 라벨 주입을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01**, **FR-02** (설정 탐색 및 BigQuery 스몰셋 구축) | **TC-02**, **TC-03** | `--dry-run` 및 `--setup-demo` 시뮬레이션 DDL/DML 확인 |
| **FR-03**, **FR-04** (GDA 프로비저닝 및 A2A Agent Card) | **TC-02**, **TC-04** | `--agent-card` JSON 합성 및 GDA 페이로드 확인 |
| **FR-05**, **FR-06** (GE App 직결 연동 및 콘솔 보조 가이드) | **TC-04**, **TC-05** | `--agent-config` 출력 및 Discovery Engine 등록 경로 확인 |
| **FR-07**, **FR-08**, **FR-09** (타임라인, 정리, 4대 라벨) | **TC-02**, **TC-06** | 골든 프롬프트 3선, `--teardown` 경로, 4대 표준 라벨 확인 |
| **NFR-01**~**NFR-04** (모의 실행, PII 배제, 독립성, FinOps) | **TC-01**, **TC-02**, **TC-06** | 1초 내 완료, `sample-project-id` 가명화 및 라벨 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 17개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 워크숍 기본 산출물 검증
- **검증 대상**: `FR-01`, `FR-02`, `FR-07`, `NFR-01`, `NFR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 1초 내 종료 코드 `0` 반환, 45분 타임라인, DDL/DML, 골든 프롬프트 3선 출력 및 `report.md` 생성

### TC-03: 데모 데이터셋 구축 및 데이터 에이전트 배포 시뮬레이션 검증
- **검증 대상**: `FR-02`, `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --setup-demo --deploy-agent`
- **기대 결과 (Pass 기준)**: `cymbal_gold` 4개 테이블, 시맨틱 뷰 및 GDA `dataAgents` 페이로드 시뮬레이션 정상 출력

### TC-04: A2A 에이전트 카드 규격 생성 검증
- **검증 대상**: `FR-04`, `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --agent-card`
- **기대 결과 (Pass 기준)**: A2UI 및 `starter_prompts`를 포함한 `a2a_agent_card.json` 규격 생성 확인

### TC-05: BigQuery Studio 수동 등록용 구성 출력 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --agent-config`
- **기대 결과 (Pass 기준)**: BigQuery Studio 콘솔 수동 등록용 `System Instructions` 및 `Verified Queries` 정상 출력

### TC-06: 비식별화 및 4대 표준 라벨링 검증
- **검증 대상**: `FR-08`, `FR-09`, `NFR-02`, `NFR-04`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명 유지, 4대 표준 라벨 포함, PII 미노출 확인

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
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 및 `a2a_agent_card.json`에 실환경 프로젝트 ID 및 PII 0건 확인.
  3. 4대 표준 라벨(`managed-by=google-cloud-0-to-1,scenario=bigquery-data-agent-starter`) 누락 없음.

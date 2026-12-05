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

# 테스트 설계서 (TDD): BigQuery Data Agent 시맨틱 메타데이터 준비도 진단 및 지능형 보강 도구

본 문서는 `bigquery-data-agent-semantic-enricher`의 기능 요구 사항(`FR-01`~`FR-10`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--enrich`, `--apply`, `-d`/`--dataset`, `-l`/`--location`, `-m`/`--model`, `-p`/`--project` 인자 파싱을 검증한다.
- **비파괴 진단 및 보강 가상 실행 검증 (`--dry-run`)**: 외부 BigQuery/Knowledge Catalog 호출 없이 내장 `cymbal_gold` 4개 테이블로 100점 만점 준비도 점수 산출, Gemini/휴리스틱 보강 계획 및 `dataplex_glossary_terms.yaml` 생성을 검증한다.
- **비파괴 기본 경계 및 거버넌스 검증**: `--apply` 미지정 시 스키마 변경 API가 호출되지 않으며, 4대 표준 라벨과 `sample-project-id` 가명화가 준수됨을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01**~**FR-05** (4대 지표 감사 및 준비도 점수 산출) | **TC-02** | `--dry-run` 실행 시 4개 테이블 점수 및 `PASS`/`WARN`/`FAIL` 등급 확인 |
| **FR-06**, **FR-07** (시맨틱 보강 및 용어집 YAML 생성) | **TC-03** | `--dry-run --enrich` 실행 시 보강 설명 및 `dataplex_glossary_terms.yaml` 확인 |
| **FR-08** (원자적 스키마 패치) | **TC-04** | `--apply` 미지정 시 쓰기 차단, 지정 시 `description`/`schema` 패치 경로 확인 |
| **FR-09**, **FR-10** (결정론적 가상 실행 및 4대 라벨링) | **TC-02**, **TC-05** | `report.md` 생성 및 4대 표준 라벨 포함 확인 |
| **NFR-01**~**NFR-04** (비파괴성, 모의 실행, 성능, 라벨 규약) | **TC-01**, **TC-02**, **TC-04**, **TC-06** | 1초 내 완료, 실환경 프로젝트 ID 미노출, 최소 권한 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 8개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 준비도 점수 산출 검증
- **검증 대상**: `FR-01`~`FR-05`, `FR-09`, `NFR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, `cymbal_gold` 4개 테이블 준비도 점수 표 출력 및 `report.md` 생성

### TC-03: 메타데이터 보강 계획 및 용어집 초안 생성 검증
- **검증 대상**: `FR-06`, `FR-07`, `NFR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --enrich`
- **기대 결과 (Pass 기준)**: 누락 테이블/컬럼 설명 보강 계획 출력 및 `dataplex_glossary_terms.yaml` 파일 생성

### TC-04: 가상 실행 모드 원자적 패치 시뮬레이션 경로 검증
- **검증 대상**: `FR-08`, `NFR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --enrich --apply`
- **기대 결과 (Pass 기준)**: 가상 실행 모드에서 실제 BigQuery 쓰기 없이 원자적 패치 시뮬레이션 경로 검증

### TC-05: 4대 표준 라벨링 및 기본 리전 반영 검증
- **검증 대상**: `FR-10`, `NFR-04`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 4대 표준 라벨(`managed-by=google-cloud-0-to-1,scenario=bigquery-data-agent-semantic-enricher`) 및 `asia-northeast3` 반영 확인

### TC-06: 커스텀 데이터셋, 리전, 모델 파라미터 및 비식별화 검증
- **검증 대상**: `NFR-01`, `NFR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -d cymbal_gold -l asia-northeast3 -m gemini-4-hydrogen`
- **기대 결과 (Pass 기준)**: 지정 파라미터 정상 반영, `sample-project-id` 가명 유지 및 PII 미노출 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 GCP API 호출 없이 모의 데이터셋으로 가상 진단 및 보강 시뮬레이션을 수행한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 진단 대상 GCP 프로젝트 ID를 지정한다. |
| `--apply` | `bool` (플래그) | `False` | 생성된 시맨틱 메타데이터를 실제 BigQuery 테이블 및 스키마에 영구 반영한다. |
| `-d`, `--dataset` | `str` | `BQ_DATASET_ID` 또는 자동 감지 | 진단 및 보강 대상 BigQuery 데이터셋 ID를 지정한다. |
| `--enrich` | `bool` (플래그) | `False` | 누락된 테이블/컬럼 설명 자동 생성 및 비즈니스 공식 템플릿 도출 모드를 활성화한다. |
| `-l`, `--location` | `str` | `asia-northeast3` | BigQuery 및 Knowledge Catalog 리전을 지정한다. |
| `-m`, `--model` | `str` | `gemini-4-hydrogen` | 시맨틱 메타데이터 지능형 생성용 Gemini 모델 ID를 지정한다 (호출 리전: `global`). |

### 테스트 조합 호출 예시

```bash
# 1. 가상 모의 데이터셋으로 준비도 진단 및 시맨틱 보강 계획 시뮬레이션
python diagnose.py --dry-run --enrich

# 2. 사내 BigQuery 데이터셋 비파괴 읽기 전용 준비도 점수 진단
python diagnose.py -p my-analytics-project -d sales_gold -l asia-northeast3

# 3. 보강된 시맨틱 설명을 실제 BigQuery 스키마에 원자적 패치 반영
python diagnose.py -d sales_gold --enrich --apply
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 내장 리테일 스몰셋(`cymbal_gold`, 4개 테이블)과 가명 프로젝트(`sample-project-id`)를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 및 `dataplex_glossary_terms.yaml`에 실환경 프로젝트 ID 및 PII 0건 확인.
  3. `--apply` 미지정 시 비파괴 읽기 전용 경계 유지.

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

본 문서는 `bigquery-data-agent-semantic-enricher`의 기능 요구 사항(`FR-01`~`FR-10`) 및 비기능 요구 사항(`NFR-01`~`NFR-05`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-10`, `TC-NFR-01`~`TC-NFR-05`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-10`)은 `TC-01`~`TC-10`으로, 모든 비기능 요구 사항(`NFR-01`~`NFR-05`)은 `TC-NFR-01`~`TC-NFR-05`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **비파괴 진단 및 보강 가상 실행 검증 (`--dry-run`)**: 외부 BigQuery/Knowledge Catalog 호출 없이 내장 `cymbal_gold` 4개 테이블로 4대 지표 개별 감사, 준비도 점수 산출, Gemini/휴리스틱 보강 계획, 용어집 YAML 생성 및 스키마 패치 경로를 각각 단언한다.
- **비파괴 기본 경계 및 거버넌스 검증**: `--apply` 미지정 시 스키마 변경 API가 호출되지 않으며, 4대 표준 라벨, 리전/모델 표준 및 `sample-project-id` 가명화가 준수됨을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (테이블 메타데이터 설명 전수 검사) | **TC-01** | 대상 데이터셋 테이블별 Table Description 존재 여부 및 30% 가중치 감사 검증 |
| **FR-02** (컬럼 설명 커버리지 및 축약어 감사) | **TC-02** | 컬럼 설명 커버리지(%) 산출 및 축약어 컬럼 결함 식별 검증 |
| **FR-03** (Knowledge Catalog 데이터 프로파일 통계 연동) | **TC-03** | Data Profile 스캔 유무 및 통계 가중치(20%) 반영 검증 |
| **FR-04** (Knowledge Catalog 비즈니스 용어집 수식 감사) | **TC-04** | 비즈니스 용어집 계산 공식(`Formula`) 바인딩 여부 및 가중치(20%) 검증 |
| **FR-05** (4대 지표 기반 100점 준비도 점수 및 등급 산출) | **TC-05** | 100점 만점 합산 점수, `PASS`/`WARN`/`FAIL` 등급 및 `report.md` 생성 검증 |
| **FR-06** (Gemini 기반 표준 설명 생성 및 휴리스틱 폴백) | **TC-06** | `--enrich` 실행 시 누락 테이블/컬럼 표준 설명 보강 계획 생성 검증 |
| **FR-07** (Knowledge Catalog 용어집 YAML 매니페스트 생성) | **TC-07** | `--enrich` 실행 시 `dataplex_glossary_terms.yaml` 파일 자동 생성 검증 |
| **FR-08** (`--apply` BigQuery 스키마 메타데이터 원자적 패치) | **TC-08** | `--dry-run --enrich --apply` 원자적 스키마 패치 시뮬레이션 경로 검증 |
| **FR-09** (`--dry-run` 결정론적 샘플 기반 스모크 실행) | **TC-09** | `cymbal_gold` 4개 모의 테이블 기준 외부 API 호출 없는 완주 검증 |
| **FR-10** (메타데이터 패치 및 가이드 내 4대 표준 라벨 주입) | **TC-10** | 출력 및 `report.md` 내 4대 표준 라벨 플래그 누락 없음 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (비파괴 읽기 전용 경계 Zero Risk) | **TC-NFR-01** | `--apply` 미지정 시 읽기 전용 유지 및 데이터 레코드 미변경 검증 |
| **NFR-02** (외부 호출 없는 결정론적 가상 실행) | **TC-NFR-02** | 인증 미구성 환경에서 `--dry-run --enrich` 1초 이내 종료 코드 `0` 검증 |
| **NFR-03** (대규모 데이터셋 스캔 확장성) | **TC-NFR-03** | `--help` 8개 옵션 출력 및 `-d` 데이터셋 지정 스캔 파이프라인 검증 |
| **NFR-04** (기본 모델 및 리전 배치 표준 준수) | **TC-NFR-04** | `-l asia-northeast3 -m gemini-4-hydrogen` 기본 리전 및 모델 ID 반영 검증 |
| **NFR-05** (실환경 프로젝트 ID 및 PII 비식별화) | **TC-NFR-05** | `sample-project-id` 및 `cymbal_gold` 가명 유지, 실명 PII 0건 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 테이블 메타데이터 설명 전수 검사 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `cymbal_gold` 4개 테이블 각각의 Table Description 충족 여부와 30% 가중치 점수가 정확히 산출된다.

### TC-02: 컬럼 설명 커버리지 및 축약어 감사 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 테이블별 전체 컬럼 대비 설명 기재율(%)과 미기술 축약어 컬럼(`amt`, `discount` 등)이 식별된다.

### TC-03: Knowledge Catalog 데이터 프로파일 통계 연동 감사 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 테이블별 Data Profile 스캔 완료 여부 및 20% 프로파일 가중치 점수가 리포트 표에 정확히 반영된다.

### TC-04: Knowledge Catalog 비즈니스 용어집 수식 감사 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 비즈니스 용어집 수식(`Formula`) 바인딩 여부와 20% 용어집 가중치 점수가 테이블별로 정확히 산출된다.

### TC-05: 4대 지표 합산 준비도 점수 및 `report.md` 생성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 확인
- **기대 결과 (Pass 기준)**: 4대 가중치 합산 점수(0~100점)와 `PASS`/`WARN`/`FAIL` 등급이 담긴 `report.md`가 자동 생성된다.

### TC-06: Gemini 기반 누락 메타데이터 보강 계획 생성 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --enrich`
- **기대 결과 (Pass 기준)**: 누락된 테이블 및 컬럼에 대한 표준 설명 보강 계획이 오류 없이 생성되어 출력된다.

### TC-07: Knowledge Catalog 용어집 YAML 매니페스트 생성 검증
- **검증 대상**: `FR-07`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run --enrich` 후 산출 파일 확인
- **기대 결과 (Pass 기준)**: 비즈니스 계산 수식을 포함한 `dataplex_glossary_terms.yaml` 파일이 로컬에 정상 생성된다.

### TC-08: BigQuery 스키마 원자적 패치(`--apply`) 시뮬레이션 검증
- **검증 대상**: `FR-08`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --enrich --apply`
- **기대 결과 (Pass 기준)**: 가상 실행 모드에서 실제 BigQuery 쓰기 없이 `description`/`schema` 원자적 패치 경로가 종료 코드 `0`으로 검증된다.

### TC-09: 결정론적 가상 실행(`--dry-run`) 스모크 검증
- **검증 대상**: `FR-09`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 내장 `cymbal_gold` 4개 모의 테이블 기준 전체 진단이 종료 코드 `0`으로 완주된다.

### TC-10: 4대 표준 리소스 라벨링 주입 검증
- **검증 대상**: `FR-10`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=bigquery-data-agent-semantic-enricher`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 누락 없이 포함된다.

### TC-NFR-01: 비파괴 읽기 전용 기본 경계 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `--apply` 미지정 상태에서 테이블 쓰기 또는 데이터 레코드 변경 API가 일절 호출되지 않는다.

### TC-NFR-02: 외부 호출 없는 가상 실행 응답성 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: GCP 인증 미구성 또는 오프라인 환경
- **실행 명령**: `python diagnose.py --dry-run --enrich`
- **기대 결과 (Pass 기준)**: 외부 네트워크 접속 없이 1초 이내에 진단 및 보강 시뮬레이션이 종료 코드 `0`으로 완료된다.

### TC-NFR-03: CLI 확장 옵션 계약 및 데이터셋 스캔 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0`을 반환하며 8개 CLI 옵션(`--dry-run`, `--config`, `-p`, `--apply`, `-d`, `--enrich`, `-l`, `-m`)과 기본값이 정상 출력된다.

### TC-NFR-04: 기본 리전 및 Gemini 모델 ID 표준 준수 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -d cymbal_gold -l asia-northeast3 -m gemini-4-hydrogen`
- **기대 결과 (Pass 기준)**: 서울 리전(`asia-northeast3`) 인프라 배치 및 `gemini-4-hydrogen`(`global` 리전) 파라미터가 정상 반영된다.

### TC-NFR-05: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-05`
- **사전 조건**: **TC-05** 및 **TC-07** 선행 완료
- **실행 명령**: `report.md` 및 `dataplex_glossary_terms.yaml` 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 및 `cymbal_gold` 가명이 유지되며 실환경 프로젝트 ID와 실명 PII가 0건임을 확인한다.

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
  1. **TC-01**~**TC-10** 및 **TC-NFR-01**~**TC-NFR-05** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 및 `dataplex_glossary_terms.yaml`에 실환경 프로젝트 ID 및 PII 0건 확인.
  3. `--apply` 미지정 시 비파괴 읽기 전용 경계 유지.

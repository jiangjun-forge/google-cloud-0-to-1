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

# 기술 상세 설계서 (TDD): BigQuery Data Agent 시맨틱 메타데이터 준비도 진단 및 지능형 보강 도구

본 문서는 `bigquery-data-agent-semantic-enricher`의 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 규격, 기능적 기술 요구 사항(`FR-01`~`FR-10`) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 4계층 런타임 토폴로지, 시퀀스 다이어그램 및 비기능 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (테이블 설명 감사) | **NFR-01** (비파괴적 진단 모델) | **FR-01** (테이블 메타데이터 전수 검사) | `diagnose.py` (`inspect_table_descriptions`) |
| **BR-02** (컬럼 설명 감사) | **NFR-01** (비파괴적 진단 모델) | **FR-02** (컬럼 커버리지 및 축약어 감사) | `diagnose.py` (`inspect_column_descriptions`) |
| **BR-03** (프로파일링 검증) | **NFR-02** (모의 실행 지원) | **FR-03** (Knowledge Catalog 프로파일 통계 연동) | `diagnose.py` (`inspect_dataplex_profiles`) |
| **BR-04** (용어집 공식 감사) | **NFR-02** (모의 실행 지원) | **FR-04** (Knowledge Catalog 비즈니스 용어집 감사) | `diagnose.py` (`inspect_catalog_glossary`) |
| **BR-05** (준비도 점수화) | **NFR-03** (실행 성능 및 확장성) | **FR-05** (4대 핵심 지표 기반 종합 점수 산출) | `diagnose.py` (`calculate_readiness_score`) |
| **BR-06** (지능형 보강 계획) | **NFR-03** (실행 성능 및 확장성) | **FR-06** (Gemini 모델 기반 표준 설명 자동 생성) | `diagnose.py` (`enrich_metadata_with_gemini`) |
| **BR-07** (용어집 템플릿화) | **NFR-03** (실행 성능 및 확장성) | **FR-07** (Knowledge Catalog 용어집 YAML 자동 생성) | `diagnose.py` (`generate_glossary_yaml`) |
| **BR-08** (스키마 패치 반영) | **NFR-01** (데이터 손상 없는 패치) | **FR-08** (BigQuery 테이블 스키마 원자적 패치) | `diagnose.py` (`apply_schema_updates`, `--apply`) |
| **BR-09** (가상 모의 실행) | **NFR-02** (안전한 무영향 실행) | **FR-09** (결정론적 샘플 기반 스모크 테스트) | `diagnose.py` (`run_mock_diagnosis`, `--dry-run`) |
| **BR-10** (자원 거버넌스 라벨링) | **NFR-04** (거버넌스 준수) | **FR-10** (사내 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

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

### 실전 호출 예시

```bash
# 1. 가상 모의 데이터셋으로 준비도 진단 및 시맨틱 보강 계획 시뮬레이션
python diagnose.py --dry-run --enrich

# 2. 사내 BigQuery 데이터셋 비파괴 읽기 전용 준비도 점수 진단
python diagnose.py -p my-analytics-project -d sales_gold -l asia-northeast3

# 3. Gemini 기반 누락 설명 보강 및 용어집 YAML 생성 (스키마 미변경)
python diagnose.py -d sales_gold --enrich -m gemini-4-hydrogen

# 4. 보강된 시맨틱 설명을 실제 BigQuery 스키마에 원자적 패치 반영
python diagnose.py -d sales_gold --enrich --apply
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `BQ_DATASET_ID` | 진단 및 보강 대상 BigQuery 데이터셋 ID | 프로젝트 내 데이터셋 자동 감지 또는 대화형 선택 (가상 실행 시 `cymbal_gold`) |
| `LOCATION` | BigQuery 및 Knowledge Catalog 리전 | 기본값 `asia-northeast3` 적용 |
| `GEMINI_MODEL` | 시맨틱 설명 생성용 Gemini 모델 ID | 기본값 `gemini-4-hydrogen` 적용 (`global` 리전 호출) |
| `AUTO_APPLY` | 스키마 패치 자동 반영 여부 | 기본값 `false` (비파괴 읽기 전용 유지) |

모든 설정 값은 다음 5단계 계층형 우선순위에 따라 해석한다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### 지표별 가중치 및 평가 기준
- **FR-01 (테이블 설명 감사, 30%)**: `(설명이 존재하는 테이블 수 / 전체 테이블 수) * 30.0`. 10자 이상의 구체적 업무 목적 및 AI 라우팅 가이드 기재 여부를 점검한다.
- **FR-02 (컬럼 설명 감사, 30%)**: `(설명이 존재하는 컬럼 수 / 전체 컬럼 수) * 30.0`. 축약어 컬럼(`amt`, `discount` 등)의 의미, 유효 범위, 계산 방식 기재 여부를 점검한다.
- **FR-03 (데이터 프로파일 통계, 20%)**: `(프로파일 통계가 수집된 테이블 수 / 전체 테이블 수) * 20.0`. Knowledge Catalog Data Profile 스캔의 카디널리티, 최솟값/최댓값, Null 비율 수집 여부를 확인한다.
- **FR-04 (비즈니스 용어집 공식, 20%)**: `(용어집 공식이 바인딩된 테이블 수 / 전체 테이블 수) * 20.0`. Knowledge Catalog 비즈니스 수식(`Formula`) 연동 여부를 확인한다.
- **FR-05 (종합 준비도 점수 산출)**: 4대 지표를 합산하여 `PASS`(80점 이상), `WARN`(60~79점), `FAIL`(60점 미만) 등급을 판정한다.
- **FR-06 (Gemini 시맨틱 보강기)**: `gemini-4-hydrogen`(`global` 리전)을 호출해 누락 설명과 제약조건을 자동 생성하며, 호출 실패 시 컬럼 명명 규칙 휴리스틱으로 폴백한다.
- **FR-07 (용어집 매니페스트 생성)**: Knowledge Catalog에 즉시 반영 가능한 `dataplex_glossary_terms.yaml`을 생성한다.
- **FR-08 (원자적 스키마 패치)**: `--apply` 지정 시 `client.update_table(table, ["description", "schema"])`로 안전하게 반영한다.
- **FR-09 (결정론적 가상 실행)**: `--dry-run` 시 4개 모의 테이블로 진단 및 보강을 완주한다.
- **FR-10 (4대 표준 라벨링)**: 리소스 패치 및 생성 가이드에 4대 표준 라벨을 주입한다.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물**: 진단 요약 및 보강 계획 보고서(`report.md`), 선언적 비즈니스 용어집 매니페스트(`dataplex_glossary_terms.yaml`).
- **검증 명령어**:
  - `python diagnose.py --help`: 8개 CLI 옵션 및 기본값 정상 출력 확인.
  - `python diagnose.py --dry-run --enrich`: 외부 API 호출 없이 4개 테이블 준비도 점수 산출, `report.md` 및 용어집 YAML 생성 확인.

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

# 기술 상세 설계서 (TDD): 임베딩 벡터 차원 축소에 따른 용량 절감 및 검색 정확도 비교 분석기

본 문서는 `embedding-dimension-tradeoff-analyzer`의 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 규격, 기능적 기술 요구 사항(`FR-01`~`FR-04`) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 4계층 런타임 토폴로지, 시퀀스 다이어그램 및 비기능 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (현장 장애 및 리스크 사전 탐지) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (차원별 Recall/MRR 및 인덱스 RAM 절감 분석) | `diagnose.py` (`evaluate_dimension_quality`, `calculate_memory_savings`) |
| **BR-02** (표준화된 자동 진단 체계 구축) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_eval_results`, `--dry-run`) |
| **BR-04**, **BR-05** (조치 가이드 및 라벨링) | **NFR-04** (자원 거버넌스 준수) | **FR-04** (티어링 처방, SDK 코드 및 콘솔 조치 가이드) | `diagnose.py` (`generate_markdown_report`), `report.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 GCP API 호출 없이 시뮬레이션 데이터로 가상 실행한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 대상 GCP 프로젝트 ID를 지정한다. |
| `--data-path` | `str` | `''` (내장 벤치마크) | 사내 실데이터 파일 경로(CSV, JSONL, TXT 지원)를 지정한다. |
| `-d`, `--dimensions` | `str` | `3072,1536,768,512,256,128` | 비교할 임베딩 차원 목록을 콤마로 구분해 지정한다 (2개 이상 필수). |
| `-l`, `--location` | `str` | `asia-northeast3` | Vertex AI 호출 리전을 지정한다. |
| `-m`, `--model` | `str` | `gemini-embedding-001` | 임베딩 파운데이션 모델 ID를 지정한다 (영어/코드 경량: `text-embedding-005`). |
| `-n`, `--projected-vectors` | `int` | `1000000` | 스토리지 및 인덱스 RAM 용량 추산용 전사 기준 벡터 수를 지정한다. |
| `-s`, `--sample-count` | `int` | `1000` | API 비용 절감을 위한 평가 테스트 표본 건수 상한을 지정한다. |

### 실전 호출 예시

```bash
# 1. 가상 시뮬레이션으로 3072d~128d 전 차원 트레이드오프 비교표 생성
python diagnose.py --dry-run

# 2. 사내 한국어 JSONL 실데이터 500건으로 3072d, 768d, 256d, 128d 정밀 벤치마크
python diagnose.py -p my-ai-project --data-path ./klue_mrc_500.jsonl -s 500 -d 3072,768,256,128

# 3. 전사 1,000만 벡터 기준 영어/코드 경량 모델(text-embedding-005) RAM 절감량 추산
python diagnose.py -m text-embedding-005 -d 768,512,256,128 -n 10000000
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `LOCATION` | Vertex AI 임베딩 호출 리전 | 기본값 `asia-northeast3` 적용 |
| `MODEL_NAME` | 임베딩 파운데이션 모델 ID | 기본값 `gemini-embedding-001` 적용 |
| `DIMENSIONS` | 비교 대상 차원 목록(콤마 구분) | 기본값 `3072,1536,768,512,256,128` 적용 |
| `SAMPLE_COUNT` | 평가 표본 건수 제한 | 기본값 `1000` 적용 |
| `PROJECTED_VECTOR_COUNT` | 인덱스 RAM 추산 기준 벡터 수 | 기본값 `1000000` 적용 |
| `DATA_PATH` | 사내 실데이터 파일 경로 | 미지정 시 내장 벤치마크 코퍼스 사용 |

모든 설정 값은 다음 5단계 계층형 우선순위에 따라 해석한다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-02** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자 > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트, 리전, 임베딩 모델(`gemini-embedding-001` 기본), 차원 목록을 확정한다. |
| **FR-02** | **BR-01** | **MRL 다차원 정확도 및 용량 트레이드오프 분석** | 기준 최대 차원(`3072d`) 대비 각 축소 차원의 Top-1/Top-3 Recall, MRR, 평균 검색 레이턴시 및 Float32 기준 인덱스 RAM 절감률을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장 시뮬레이션 데이터를 기반으로 전체 벤치마크 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04, BR-05** | **티어링 처방, SDK 코드 및 4대 라벨 안내** | Tier 1/2/3 권장 차원, `google-genai` SDK `output_dimensionality` 적용 코드, Vector Search 콘솔 Bare URL 및 4대 표준 라벨을 `report.md`에 출력한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 차원별 성능/RAM 점유 현황, 종합 비교표, 3대 티어링 권고안 및 `google-genai` SDK 적용 코드를 포함한다.
- **검증 명령어**:
  - `python diagnose.py --help`: 9개 CLI 옵션 및 기본값 정상 출력 확인.
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 및 `report.md` 갱신 확인.

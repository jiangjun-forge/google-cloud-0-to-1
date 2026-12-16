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

# 테스트 설계서 (TDD): 임베딩 벡터 차원 축소에 따른 용량 절감 및 검색 정확도 비교 분석기

본 문서는 `embedding-dimension-tradeoff-analyzer`의 기능 요구 사항(`FR-01`~`FR-07`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-07`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-07`)은 `TC-01`~`TC-07`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-04`)은 `TC-NFR-01`~`TC-NFR-04`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 Vertex AI 호출 없이 `3072d`~`128d` 전 차원 Recall/MRR 평가, Float32 인덱스 RAM 절감량 추산, 3대 티어링 권고, SDK 코드 및 `report.md` 생성을 각각 단언한다.
- **비용 상한 및 비대화형 호환성 검증**: 표본 건수 제한(`--sample-count`), 가명화(`sample-project-id`), 서울 리전 기본 배치 및 비대화형 파이프 실행 무정지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (계층형 환경 설정 탐색 및 모델/차원/표본 확정) | **TC-01** | `--help` 9개 옵션 및 커스텀 `-m`/`-d`/`-s`/`-n` 파라미터 해석 검증 |
| **FR-02** (기준 차원 대비 Top-1/Top-3 Recall 및 MRR 평가) | **TC-02** | `3072d` 기준 차원별 Top-1/Top-3 Recall, MRR 및 레이턴시 산출 검증 |
| **FR-03** (Float32 기준 인덱스 RAM 절감량 및 절감률 산출) | **TC-03** | 전사 1,000만 벡터(`-n 10000000`) 기준 차원별 RAM 절감량 추산 검증 |
| **FR-04** (`--dry-run` 외부 무호출 스모크 테스트 모드) | **TC-04** | 외부 Vertex AI API 호출 없이 1초 이내 종료 코드 `0` 완주 검증 |
| **FR-05** (Tier 1/2/3 권고 및 `output_dimensionality` SDK 처방) | **TC-05** | 3대 티어링 권고 및 `google-genai` SDK 적용 코드 출력 검증 |
| **FR-06** (`report.md` 자동 덮어쓰기 및 콘솔 Bare URL 출력) | **TC-06** | 스크립트 디렉터리 `report.md` 생성 및 Vector Search 콘솔 URL 포함 검증 |
| **FR-07** (Vector Search 및 BigQuery 가이드 내 4대 표준 라벨 주입) | **TC-07** | 출력 및 `report.md` 내 4대 표준 라벨 플래그 포함 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (최소 IAM 권한 및 비용 상한 표본 제한) | **TC-NFR-01** | 진단 실행 중 클라우드 인덱스 미생성 및 표본 상한 준수 검증 |
| **NFR-02** (비대화형 환경 무정지 호환성) | **TC-NFR-02** | 파이프 비대화형 입력(`echo ""`) 시 입력 대기 없이 종료 코드 `0` 반환 검증 |
| **NFR-03** (민감 정보 및 실환경 프로젝트 비식별화) | **TC-NFR-03** | `sample-project-id` 가명 유지 및 실환경 프로젝트 ID, PII 0건 검증 |
| **NFR-04** (서울 리전 및 통합 MRL 모델 기본값 준수) | **TC-NFR-04** | 기본 모델 `gemini-embedding-001` 및 리전 `asia-northeast3` 반영 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 CLI 옵션 계약 및 파라미터 해석 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0`을 반환하며 9개 CLI 옵션과 기본값이 정상 출력된다.

### TC-02: MRL 다차원 Top-1/Top-3 Recall 및 MRR 평가 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 기준 최대 차원(`3072d`) 대비 `1536d`, `768d`, `512d`, `256d`, `128d` 각각의 Top-1/Top-3 Recall, MRR 및 검색 레이턴시 비교표가 출력된다.

### TC-03: 전사 벡터 규모 기반 Float32 인덱스 RAM 절감량 추산 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -m text-embedding-005 -d 768,512,256,128 -n 10000000 -s 500`
- **기대 결과 (Pass 기준)**: 지정 모델, 차원 목록, 전사 1,000만 벡터 기준 Float32 인덱스 RAM 절감량 및 500건 표본 상한이 정확히 반영된다.

### TC-04: 외부 무호출 가상 실행(`--dry-run`) 스모크 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 미구성 또는 오프라인 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 Vertex AI API 호출 없이 1초 이내에 종료 코드 `0`으로 완료된다.

### TC-05: Tier 1/2/3 티어링 권고 및 `google-genai` SDK 코드 출력 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: Tier 1/2/3 권장 차원 안내와 `google-genai` SDK `output_dimensionality` 적용 코드 스니펫이 출력된다.

### TC-06: 마크다운 리포트(`report.md`) 자동 생성 및 콘솔 URL 검증
- **검증 대상**: `FR-06`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 파일 확인
- **기대 결과 (Pass 기준)**: 스크립트 디렉터리 절대 경로에 `report.md`가 자동 생성(덮어쓰기)되며 Vertex AI Vector Search 콘솔 Bare URL이 포함된다.

### TC-07: 4대 표준 리소스 라벨링 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=embedding-dimension-tradeoff-analyzer`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 누락 없이 포함된다.

### TC-NFR-01: 최소 IAM 권한, 비파괴 경계 및 표본 상한 준수 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실행 중 클라우드 인덱스 생성 등 쓰기 API를 호출하지 않으며 기본 표본 상한(1,000건)을 준수한다.

### TC-NFR-02: 비대화형 파이프 입력 무정지 실행 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `not sys.stdin.isatty()` 감지 시 대화형 선택기를 우회해 입력 대기(Hang) 없이 종료 코드 `0`을 반환한다.

### TC-NFR-03: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명이 유지되며 실환경 프로젝트 ID 및 실명 PII가 0건임을 확인한다.

### TC-NFR-04: 서울 리전 및 통합 MRL 모델 기본값 준수 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 기본 모델 `gemini-embedding-001`과 기본 리전 `asia-northeast3`가 출력과 `report.md`에 정확히 반영된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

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

### 테스트 조합 호출 예시

```bash
# 1. 사내 한국어 JSONL 실데이터 500건으로 3072d, 768d, 256d, 128d 정밀 벤치마크
python diagnose.py -p my-ai-project --data-path ./klue_mrc_500.jsonl -s 500 -d 3072,768,256,128

# 2. 전사 1,000만 벡터 기준 영어/코드 경량 모델(text-embedding-005) RAM 절감량 추산
python diagnose.py -m text-embedding-005 -d 768,512,256,128 -n 10000000
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 내장 MRL 다차원 벤치마크 시뮬레이션 표본(1,000건 기준)을 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-07** 및 **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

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

본 문서는 `embedding-dimension-tradeoff-analyzer`의 기능 요구 사항(`FR-01`~`FR-04`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--data-path`, `-d`/`--dimensions`, `-m`/`--model`, `-s`/`--sample-count`, `-n`/`--projected-vectors`, `-l`/`--location`, `-p`/`--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 Vertex AI 호출 없이 `3072d`~`128d` 전 차원 Recall/MRR, 인덱스 RAM 절감률 및 3대 티어링 권고 출력을 1초 이내에 검증한다.
- **비용 상한 및 비대화형 호환성 검증**: 표본 건수 제한(`--sample-count`), 가명화(`sample-project-id`), 비대화형 파이프 실행 무정지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **TC-01**, **TC-03** | `--help` 및 커스텀 `-m`/`-d`/`-s`/`-n` 옵션 해석 확인 |
| **FR-02** (MRL 다차원 정확도 및 용량 트레이드오프 분석) | **TC-02**, **TC-03** | `3072d` 기준 차원별 Top-1/Top-3 Recall, MRR 및 RAM 절감률 확인 |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-02** | 1초 내 종료 코드 `0` 반환 및 `report.md` 생성 확인 |
| **FR-04** (티어링 처방, SDK 코드 및 4대 라벨 안내) | **TC-04**, **TC-05** | Tier 1/2/3 권고, `output_dimensionality` SDK 코드, 4대 라벨 확인 |
| **NFR-01**~**NFR-04** (최소 IAM, 비대화형, 비식별화, 라벨) | **TC-02**, **TC-05**, **TC-06** | 비파괴 실행, 비대화형 파이프 호환, 가명화 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 9개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 차원별 트레이드오프 비교 검증
- **검증 대상**: `FR-02`, `FR-03`, `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 1초 내 종료 코드 `0` 반환, `3072d`~`128d` 비교표 및 `report.md` 생성

### TC-03: 커스텀 모델, 차원 목록 및 표본 규모 옵션 검증
- **검증 대상**: `FR-01`, `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -m text-embedding-005 -d 768,512,256,128 -n 10000000 -s 500`
- **기대 결과 (Pass 기준)**: 지정 모델, 차원 목록, 1,000만 벡터 RAM 추산 및 500건 표본 상한 반영

### TC-04: 티어링 권고 및 SDK 적용 코드 포함 검증
- **검증 대상**: `FR-04`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: Tier 1/2/3 티어링 권고, `google-genai` SDK `output_dimensionality` 코드 및 Vector Search URL 포함

### TC-05: 4대 표준 라벨링 및 비식별화 감사 검증
- **검증 대상**: `FR-04`, `NFR-03`, `NFR-04`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 라벨 및 비식별화 검사
- **기대 결과 (Pass 기준)**: 4대 표준 라벨 포함, 실환경 프로젝트 ID 및 PII 0건 확인

### TC-06: 비대화형 파이프 입력 방어 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`, `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환 및 클라우드 인덱스 미생성 확인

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
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

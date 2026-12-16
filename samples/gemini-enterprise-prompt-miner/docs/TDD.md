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

# 테스트 설계서 (TDD): Gemini Enterprise 프롬프트 마이너 (gemini-enterprise-prompt-miner)

본 문서는 `gemini-enterprise-prompt-miner`의 기능 요구 사항(`FR-01`~`FR-06`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-06`, `TC-NFR-01`~`TC-NFR-04`), 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: BigQuery 감사 로그 세션 묶음(`FR-01`), 인라인 6대 PII 마스킹 및 `emp-xxxx` 가명화(`FR-02`), BigQuery 내장 임베딩 및 직교 폴백(`FR-03`), Auto-K K-Means++ 코사인 군집화(`FR-04`), 3R 자산화 리포트 생성(`FR-05`), 4대 표준 라벨링(`FR-06`)과 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 12개 플래그 정의 및 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP 호출 없이 내장 모의 질의 데이터셋과 `sample-project-id` 가명으로 종단간 파이프라인을 검증한다.
  - **로컬 입력 및 옵션 분기 검증**: `--input`, `--clusters`, `--no-group-sessions`, `--no-pii-masking`, `--output` 조합 동작을 확인한다.
  - **실환경 통합 검증**: BigQuery 감사 로그 데이터셋(`cloudaudit_googleapis_com_data_access`) 및 `ML.GENERATE_EMBEDDING` 원격 모델 연동을 검증한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **FR-01** (`cloudaudit_googleapis_com_data_access` 세션 병합 쿼리) | **TC-01** | `diagnose.py` (`--no-group-sessions` 분기 및 세션 병합) |
| **FR-02** (6대 PII 정규식 살균 및 `emp-xxxx` 솔트 해시) | **TC-02** | `diagnose.py`, `report.md` |
| **FR-03** (`ML.GENERATE_EMBEDDING` + `gemini-embedding-001`) | **TC-03** | `diagnose.py` (원격 모델 및 직교 벡터 폴백) |
| **FR-04** (Auto-K 결정식 및 K-Means++ 코사인 군집화) | **TC-04** | `diagnose.py`, `report.md` (`--clusters auto` 및 고정 K) |
| **FR-05** (자산 유형 매핑 및 `report.md` 생성) | **TC-05** | `diagnose.py`, `report.md` (`--output` 저장) |
| **FR-06** (BigQuery 데이터셋 및 가이드 4대 표준 라벨 주입) | **TC-06** | `diagnose.py`, `report.md` |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **NFR-01** (순수 Python 단일 실행 및 최소 권한 준수) | **TC-NFR-01** | `diagnose.py` (`--help` 12개 옵션 및 읽기 전용) |
| **NFR-02** (인라인 PII 보호 및 임직원 가명화) | **TC-NFR-02** | `diagnose.py`, `report.md` (원문 PII 0건) |
| **NFR-03** (결정론적 가상 실행 및 미구성 폴백) | **TC-NFR-03** | `diagnose.py`, `report.md` (`sample-project-id`) |
| **NFR-04** (기본 임베딩 모델 및 리전 규약 준수) | **TC-NFR-04** | `diagnose.py` (`gemini-embedding-001`, `asia-northeast3`) |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 멀티 턴 세션 묶음 및 단일 질의 분기 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run && python diagnose.py --dry-run --no-group-sessions --clusters 10`
- **기대 결과 (Pass 기준)**: 기본 실행 시 `session_id` 기반 멀티 턴 병합이 수행되고, `--no-group-sessions` 지정 시 단일 질의 단위로 처리

### TC-02: 인라인 6대 PII 마스킹 및 임직원 `emp-xxxx` 가명화 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 주민등록번호, 계좌번호, 전화번호, 이메일, 신용카드, IP가 인라인 마스킹되고 계정이 `emp-xxxx`로 치환

### TC-03: BigQuery 단일 내장 임베딩 및 직교 벡터 폴백 검증
- **검증 대상**: `FR-03`
- **사전 조건**: BigQuery 원격 모델 구성 또는 가상 실행 환경
- **실행 명령**: `python diagnose.py --dry-run --model gemini_embedding_001`
- **기대 결과 (Pass 기준)**: `ML.GENERATE_EMBEDDING` 512차원 MRL 규격 적용 및 원격 모델 미구성 시 직교 시뮬레이션 벡터로 무중단 폴백

### TC-04: 자율 적응형 Auto-K 및 K-Means++ 코사인 군집화 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --clusters auto && python diagnose.py --dry-run --clusters 10`
- **기대 결과 (Pass 기준)**: `auto` 모드에서 동적 군집 수 도출 및 고정 정수(`10`) 지정 시 지정 군집 수 기준 코사인 군집화 완료

### TC-05: 3R 기반 자산 유형 매핑 및 커스텀 리포트(`--output`) 생성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run --output custom_report.md`
- **기대 결과 (Pass 기준)**: `custom_report.md`가 생성되며 3대 자산 유형(`API 연동 도구`, `지식 검색 에이전트`, `자율 복구 에이전트`) 매핑 표 포함

### TC-06: BigQuery 데이터셋 4대 표준 라벨 주입 검증
- **검증 대상**: `FR-06`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-prompt-miner`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-NFR-01: 순수 Python 단일 실행, CLI 계약 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 12개 CLI 플래그와 기본값이 누락 없이 출력되며 BigQuery 원본 테이블 미변조 확인

### TC-NFR-02: 인라인 PII 보호 및 원문 비노출 감사 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: 원문 이메일, 주민등록번호, 계좌번호, 전화번호 등 개인 식별 정보 잔존 0건 확인

### TC-NFR-03: 결정론적 가상 실행 및 가명화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출과 입력 대기 없이 종료 코드 `0` 반환 및 `sample-project-id` 가명 유지 확인

### TC-NFR-04: 기본 임베딩 모델(`gemini-embedding-001`) 및 리전(`asia-northeast3`) 규약 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: `LOCATION` 환경 변수 미설정 상태
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `gemini-embedding-001` 원격 임베딩 모델 및 `asia-northeast3` BigQuery 기본 리전 표준 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 모의 질의 데이터(60건, 24개 세션)로 가상 분석 실행 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project` | `str` | `""` (자동 감지) | BigQuery 감사 로그 및 내장 임베딩 연동용 GCP 프로젝트 ID |
| `--clusters` | `str` | `auto` | 도출할 업무 군집 수 K (`auto` 모수 기반 자율 계산 또는 정수 지정) |
| `--dataset` | `str` | `gemini_logging` | BigQuery 프롬프트 감사 로그 데이터세트 ID |
| `--days` | `int` | `30` | 분석 대상 최근 기간 일수 |
| `--input` | `str` | `""` | 로컬 JSONL 파일 경로 (생략 시 BigQuery 또는 모의 데이터 사용) |
| `--location` | `str` | `asia-northeast3` | BigQuery 데이터세트 리전 |
| `--model` | `str` | `gemini_embedding_001` | BigQuery 내장 원격 임베딩 모델 이름 |
| `--no-group-sessions` | `bool` (플래그) | `False` | 멀티 턴 대화 묶음 처리 비활성화 및 단일 질의 단위 분석 |
| `--no-pii-masking` | `bool` (플래그) | `False` | 프라이버시 인라인 PII 마스킹 비활성화 |
| `--output` | `str` | `report.md` | 출력 보고서 마크다운 파일명 |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 최근 14일 BigQuery 감사 로그에서 Auto-K로 3R 마이크로 업무 발굴
python diagnose.py --project my-gcp-project --dataset gemini_logging --days 14 --clusters auto

# 2. 로컬 JSONL 프롬프트 로그 파일을 15개 군집으로 지정 분석하여 별도 파일 저장
python diagnose.py --input ./prompts.jsonl --clusters 15 --output custom_report.md

# 3. 멀티 턴 묶음 없이 단일 질의 단위로 모의 분석 테스트
python diagnose.py --dry-run --no-group-sessions --clusters 10
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **모의 데이터**: `--dry-run` 실행 시 내장 모의 프롬프트 데이터셋과 가명 프로젝트 `sample-project-id`를 사용하여 실환경 자격 증명 및 과금 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - **TC-01**~**TC-06**, **TC-NFR-01**~**TC-NFR-04** 전 항목 100% 통과 및 종료 코드 `0` 반환.
  - 생성된 `report.md`에 PII 원문, 실환경 프로젝트 ID, 자격 증명 잔존 0건.
  - BigQuery 감사 테이블 가용 시 실환경 연동 또는 원격 모델 부재 시 정상 폴백 동작 확인.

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

# 테스트 설계서 (TDD): Gemini Enterprise 공식 프롬프트/응답 로깅 및 계정별 사용량 분석기 (gemini-enterprise-usage-by-account)

본 문서는 `gemini-enterprise-usage-by-account`의 기능 요구 사항(`FR-01`~`FR-05`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 공식 내장 로깅 안내(`FR-01`), BigQuery 파티션 필터 집계 SQL(`FR-02`), 결정론적 가상 실행(`FR-03`), 마크다운 리포트 생성(`FR-04`), 4대 표준 라벨링(`FR-05`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 5개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: BigQuery 권한 없이 내장 모의 집계 데이터와 가명 프로젝트(`sample-project-id`)로 종단간 실행을 확인한다.
  - **실환경 통합 검증**: BigQuery 감사 로그 데이터셋(`gemini_enterprise_logs`) 조회 및 기간 파라미터(`-d`) 반영을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **FR-01** (공식 내장 로깅 설정 안내) | **TC-01** | `diagnose.py`, `README.md`, `report.md` |
| **FR-02** (BigQuery 공식 집계 SQL 생성 및 실행) | **TC-02** | `diagnose.py`, `report.md` |
| **FR-03** (결정론적 가상 실행 스모크 테스트) | **TC-03** | `diagnose.py` |
| **FR-04** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | **TC-04** | `diagnose.py`, `report.md` |
| **FR-05** (사내 거버넌스 4대 필수 표준 라벨링 주입) | **TC-05** | `diagnose.py`, `README.md`, `report.md` |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **NFR-01** (순수 Python 단일 실행) | **TC-NFR-01** | `diagnose.py` |
| **NFR-02** (최소 IAM 권한 준수) | **TC-NFR-02** | `diagnose.py` |
| **NFR-03** (사내 식별 정보 비식별화) | **TC-NFR-03** | `diagnose.py`, `report.md` |
| **NFR-04** (기본 리전 및 비대화형 호환성) | **TC-NFR-04** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: Gemini Enterprise app 공식 내장 로깅 설정 안내 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: Gemini Enterprise app 관리 콘솔(`Settings > Audit & Compliance`) 기반 BigQuery 직접 내보내기 활성화 절차가 터미널 출력과 `report.md`에 누락 없이 출력된다.

### TC-02: BigQuery 공식 집계 SQL 생성 및 기간 파라미터 반영 검증
- **검증 대상**: `FR-02`
- **사전 조건**: Python 3.11+ 공용 가상 환경(실환경 조회 시 `roles/bigquery.dataViewer`, `roles/bigquery.jobUser` 보유).
- **실행 명령**: `python diagnose.py --dry-run -d 14` (실환경: `python diagnose.py -p <PROJECT_ID> --dataset gemini_enterprise_logs -d 7`)
- **기대 결과 (Pass 기준)**: 일자별 파티션 필터(`_TABLE_SUFFIX`)가 지정 기간(14일/7일)으로 반영된 집계 SQL이 출력되고, 사용자 계정(`user_email`)별 호출 수, 입력/출력/총 토큰, 평균 지연 시간이 산출된다.

### TC-03: 결정론적 가상 실행(`--dry-run`) 스모크 테스트 검증
- **검증 대상**: `FR-03`
- **사전 조건**: BigQuery 자격 증명 및 네트워크 호출이 차단된 로컬 실행 환경.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 BigQuery API 호출 없이 0.5초 이내 종료 코드 0을 반환하며, 내장 가상 데이터를 기반으로 계정별 토큰 랭킹표와 집계 SQL을 출력한다.

### TC-04: 표준 마크다운 리포트(`report.md`) 자동 생성 및 덮어쓰기 검증
- **검증 대상**: `FR-04`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실행 후 `report.md`가 표준 마크다운 구조로 자동 생성 및 갱신되며, 터미널 출력 핵심 항목(계정별 토큰 랭킹, 집계 SQL, 콘솔 조치 가이드)이 일관되게 기록된다.

### TC-05: 사내 거버넌스 4대 필수 표준 라벨링 주입 검증
- **검증 대상**: `FR-05`
- **사전 조건**: `TC-04` 실행 후 생성된 `report.md` 및 `README.md` 파일 존재.
- **실행 명령**: `report.md`, `README.md`, `diagnose.py` 내 BigQuery 데이터셋 생성 명령 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-usage-by-account`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 누락 없이 포함된다.

### TC-NFR-01: 순수 Python 단일 실행 및 CLI 계약 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 외부 쉘 래퍼(`run.sh`)나 상주 VM이 없는 크로스 플랫폼 터미널 환경.
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0을 반환하고, 5개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `--dataset`, `-d`/`--days`)가 누락 없이 출력된다.

### TC-NFR-02: 최소 IAM 권한 준수 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: `roles/bigquery.dataViewer`, `roles/bigquery.jobUser` 읽기 권한만 보유한 테스트 계정.
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> --dataset gemini_enterprise_logs -d 7`
- **기대 결과 (Pass 기준)**: BigQuery 쓰기 또는 데이터셋 삭제 권한 없이 읽기 전용 집계 쿼리만으로 정상 실행 완료되며, 문서와 코드에 과도한 관리자 권한을 요구하지 않는다.

### TC-NFR-03: 사내 식별 정보 비식별화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: `--dry-run` 실행으로 생성된 `report.md` 존재.
- **실행 명령**: `python diagnose.py --dry-run` 실행 후 `report.md` 및 소스 코드 정적 검사
- **기대 결과 (Pass 기준)**: 실제 사내 프로젝트 ID, 실명, 이메일 PII, 시크릿 잔존 0건이며 가명 프로젝트 `sample-project-id`만 사용된다.

### TC-NFR-04: 기본 리전(`asia-northeast3`) 및 비대화형 CI/CD 호환성 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: 표준 입력이 리다이렉트된 비대화형 쉘 환경(`isatty() == False`).
- **실행 명령**: `python diagnose.py --dry-run < /dev/null`
- **기대 결과 (Pass 기준)**: 대화형 입력 대기(Hang) 없이 종료 코드 0으로 즉시 종료되며, BigQuery 데이터셋 기본 리전으로 `asia-northeast3`이 안내된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 BigQuery 쿼리 없이 가상 분석 리포트 시뮬레이션 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 자동 감지 | Google Cloud 프로젝트 ID (미지정 시 활성 프로젝트 자동 감지) |
| `--dataset` | `str` | `BQ_DATASET_ID` 또는 `gemini_enterprise_logs` | BigQuery 대상 로그 데이터셋 ID |
| `-d`, `--days` | `int` | `DAYS` 또는 `7` | 조회 대상 최근 기간 일수 |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 특정 프로젝트와 BigQuery 데이터셋에서 최근 30일 계정별 토큰 사용량 집계
python diagnose.py -p my-gcp-project --dataset gemini_enterprise_logs -d 30

# 2. 최근 7일 기본 데이터셋 빠른 조회
python diagnose.py -d 7

# 3. BigQuery 권한 없이 모의 집계 SQL 및 리포트 생성 검증
python diagnose.py --dry-run -d 14
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **모의 데이터**: `--dry-run` 실행 시 내장 모의 사용량 데이터와 가명 프로젝트 `sample-project-id`를 사용하여 실환경 자격 증명 및 과금 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-05`, `TC-NFR-01`~`TC-NFR-04` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-02`, `TC-NFR-02` BigQuery 읽기 전용 집계 쿼리 정상 실행 확인.

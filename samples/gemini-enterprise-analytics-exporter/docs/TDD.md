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

# 테스트 설계서 (TDD): Gemini Enterprise 사용자 채택률 분석 및 유휴 라이선스 회수 진단기 (`gemini-enterprise-analytics-exporter`)

본 문서는 `gemini-enterprise-analytics-exporter`의 기능 요구 사항(`FR-01`~`FR-07`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-07`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--dataset`, `--table`, `--threshold-days`, `--seat-cost`, `--json`, `--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 API 호출 없이 부서별 모의 데이터로 4단계 활동 등급(`High`/`Moderate`/`Low`/`Dormant`), 유휴 라이선스 회수 대상, BigQuery DDL 및 `report.md` 생성을 1초 이내에 검증한다.
- **JSON 출력 및 비식별화 검증**: `--json` 파이프라인 호환, 비대화형 실행 무정지 및 가명(`sample-project-id`, `example.com`) 유지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **FR-01** (계층형 설정 및 임계치, 단가, BigQuery 파싱) | **TC-01** | `--help` 및 `--threshold-days`/`--seat-cost`/`--dataset` 확인 |
| **FR-02** (4단계 활동 등급 및 월간 절감액 집계) | **TC-02** | `Dormant` 유휴 계정 선별 및 월간 절감액 산출 확인 |
| **FR-03** (`DATE` 파티션 및 부서 클러스터링 DDL 생성) | **TC-03** | 커스텀 데이터세트/테이블 반영 BigQuery DDL 생성 확인 |
| **FR-04** (`--dry-run` 시뮬레이션 스모크 모드) | **TC-04** | 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 확인 |
| **FR-05** (`--json` 구조화 표준 출력) | **TC-05** | `--dry-run --json` 유효한 JSON 파싱 및 회수 배열 확인 |
| **FR-06** (Workspace 콘솔 Bare URL 및 `report.md` 생성) | **TC-06** | `report.md` 생성, 콘솔 URL 및 회수 가이드 포함 확인 |
| **FR-07** (`bq mk` 및 리소스 4대 표준 라벨 주입) | **TC-07** | `bq mk` 안내 내 4대 표준 라벨 플래그 포함 확인 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **NFR-01** (최소 IAM 권한 준수) | **TC-NFR-01** | 읽기/가이드 모드 실행 및 실제 라이선스 미회수 확인 |
| **NFR-02** (비대화형 환경 호환성) | **TC-NFR-02** | 빈 표준 입력 파이프에서 입력 대기 없이 종료 확인 |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-NFR-03** | 가명(`sample-project-id`, `example.com`) 유지 및 실명 이메일 0건 확인 |
| **NFR-04** (기본 리전 규약 준수) | **TC-NFR-04** | BigQuery 기본 배포 리전 `asia-northeast3` 적용 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 환경 설정 및 분석 파라미터 커스텀 옵션 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help && python diagnose.py --dry-run --threshold-days 60 --seat-cost 30.0`
- **기대 결과 (Pass 기준)**: 8개 CLI 옵션 정상 출력 및 60일 임계 일수, 좌석 단가(`30.0`) 파라미터가 분석에 반영

### TC-02: 사용자별 4단계 활동 등급 및 유휴 라이선스 회수 집계 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `High`, `Moderate`, `Low`, `Dormant` 부서별 채택률 집계와 유휴 라이선스 회수 대상, 월간 절감액 출력

### TC-03: BigQuery 파티셔닝 및 클러스터링 적재 DDL 생성 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --dataset ge_finops --table adoption_daily`
- **기대 결과 (Pass 기준)**: 지정 데이터세트(`ge_finops`)와 테이블(`adoption_daily`)에 `PARTITION BY DATE` 및 `CLUSTER BY` 절이 포함된 DDL 출력

### TC-04: 가상 실행(`--dry-run`) 시뮬레이션 스모크 모드 속도 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 내 종료 코드 `0` 반환

### TC-05: 자동화 파이프라인용 JSON 구조화 출력 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 부서별 채택률 및 회수 대상 배열 포함

### TC-06: 라이선스 회수 콘솔 가이드 및 `report.md` 생성 검증
- **검증 대상**: `FR-06`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `report.md` 생성 및 Google Workspace 관리 콘솔 Bare URL, 회수 가이드 섹션 포함 확인

### TC-07: BigQuery 데이터세트 4대 표준 라벨 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-analytics-exporter`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-NFR-01: 최소 IAM 권한 및 비파괴 안전성 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 읽기 전용 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실제 Workspace 라이선스 회수나 클라우드 자원 변경 없이 진단 및 가이드 출력만 수행

### TC-NFR-02: 비대화형 파이프 입력 방어 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환

### TC-NFR-03: 민감 정보 비식별화 및 보안 규약 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: `sample-project-id`, `example.com` 가명 유지 및 실환경 프로젝트 ID, 실명 이메일 0건 확인

### TC-NFR-04: 기본 배포 리전(`asia-northeast3`) 적용 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 BigQuery DDL 리전 검사
- **기대 결과 (Pass 기준)**: BigQuery 데이터세트 기본 배포 리전으로 `asia-northeast3` 표준 적용 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 실제 API 호출 없이 가상 부서 데이터로 진단한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `--project` | `str` | 환경 변수 또는 `gcloud` 활성 프로젝트 | 대상 GCP 프로젝트 ID. |
| `--dataset` | `str` | `gemini_analytics` (`BQ_DATASET_ID`) | BigQuery 적재 대상 데이터세트명. |
| `--json` | flag (`bool`) | `False` | 진단 결과를 JSON 포맷으로 표준 출력한다. |
| `--seat-cost` | `float` | `30.0` (`SEAT_COST_USD`) | 라이선스 1좌석당 월간 단가(USD, 공식 요금 페이지 참조). |
| `--table` | `str` | `user_adoption_metrics` (`BQ_TABLE`) | BigQuery 적재 대상 테이블명. |
| `--threshold-days` | `int` | `30` (`INACTIVITY_DAYS_THRESHOLD`) | 유휴 라이선스 판단 미사용 기준 일수. |

### 테스트 조합 호출 예시

```bash
# 1. 60일 미사용 기준 및 커스텀 좌석 단가로 유휴 라이선스 분석
python diagnose.py --project my-ge-proj --threshold-days 60 --seat-cost 30.0

# 2. 지정 BigQuery 데이터세트/테이블 대상 JSON 출력
python diagnose.py --dataset ge_finops --table adoption_daily --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 가명 사용자(`user1@example.com`~) 및 부서별 채택률 시뮬레이션 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-07**, **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID, 실명 이메일 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

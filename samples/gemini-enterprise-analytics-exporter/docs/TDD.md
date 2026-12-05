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

본 문서는 `gemini-enterprise-analytics-exporter`의 기능 요구 사항(`FR-01`~`FR-04`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--dataset`, `--table`, `--threshold-days`, `--seat-cost`, `--json`, `--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 API 호출 없이 부서별 모의 데이터로 4단계 활동 등급(`High`/`Moderate`/`Low`/`Dormant`), 유휴 라이선스 회수 대상, BigQuery DDL 및 `report.md` 생성을 1초 이내에 검증한다.
- **JSON 출력 및 비식별화 검증**: `--json` 파이프라인 호환, 비대화형 실행 무정지 및 가명(`sample-project-id`, `example.com`) 유지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **TC-01**, **TC-03** | `--help` 및 커스텀 `--threshold-days`/`--seat-cost`/`--dataset` 확인 |
| **FR-02** (사용자별 활동 등급 및 유휴 라이선스 진단) | **TC-02**, **TC-03** | `Dormant` 회수 대상 및 월간 절감액 산출 확인 |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-02**, **TC-04** | 1초 내 종료 코드 `0`, `report.md` 및 `--json` 출력 확인 |
| **FR-04** (BigQuery DDL, 콘솔 URL 및 4대 라벨) | **TC-05** | 파티션/클러스터링 DDL, 4대 라벨 및 Workspace 콘솔 URL 확인 |
| **NFR-01**~**NFR-04** (최소 IAM, 비대화형, 비식별화, 라벨) | **TC-02**, **TC-05**, **TC-06** | 비파괴 실행, 비대화형 파이프 호환, 가명화 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 8개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 유휴 라이선스 회수 분석 검증
- **검증 대상**: `FR-02`, `FR-03`, `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 1초 내 종료 코드 `0` 반환, 부서별 채택률, `Dormant` 회수 권고 출력 및 `report.md` 생성

### TC-03: 임계 일수, 좌석 단가 및 BigQuery 대상 커스텀 옵션 검증
- **검증 대상**: `FR-01`, `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --threshold-days 60 --seat-cost 30.0 --dataset ge_finops --table adoption_daily`
- **기대 결과 (Pass 기준)**: 60일 임계치, 좌석 단가 및 커스텀 BigQuery 대상이 DDL과 절감액에 반영

### TC-04: JSON 구조화 출력 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 부서별 채택률 및 회수 대상 배열 포함

### TC-05: 4대 표준 라벨링, BigQuery DDL 및 비식별화 감사 검증
- **검증 대상**: `FR-04`, `NFR-03`, `NFR-04`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 4대 표준 라벨, BigQuery DDL 포함 및 실환경 프로젝트 ID, 실명 이메일 0건 확인

### TC-06: 비대화형 파이프 입력 방어 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`, `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환 및 클라우드 자원 미생성 확인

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
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID, 실명 이메일 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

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

# 기술 상세 설계서 (TDD): Gemini Enterprise 사용자 채택률 분석 및 유휴 라이선스 회수 진단기 (`gemini-enterprise-analytics-exporter`)

본 문서는 `gemini-enterprise-analytics-exporter` 도구의 CLI 인터페이스, 환경 변수 폴백 규격, 기능 요구 사항(FR-01~) 및 산출물 검증 기준을 정의한다. 비즈니스 배경은 [BRD](BRD.md)에서, 4계층 시스템 토폴로지와 시퀀스 다이어그램 및 비기능 거버넌스(NFR-01~)는 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` |
| **BR-02** (사용자별 활동 지표 및 유휴 라이선스 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` |
| **BR-03** (가상 실행 스모크 테스트 지원) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` |
| **BR-04** (BigQuery DDL 및 라이선스 회수 조치 가이드) | **NFR-04** (표준 리소스 라벨링) | **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리) | `diagnose.py`, `report.md` |
| **BR-05** (표준 리소스 라벨링 적용 의무화) | **NFR-04** (표준 리소스 라벨링) | **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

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

### 실전 호출 예시

```bash
# 1. 가상 실행 스모크 테스트
python diagnose.py --dry-run

# 2. 60일 미사용 기준 및 커스텀 좌석 단가로 유휴 라이선스 분석
python diagnose.py --project my-ge-proj --threshold-days 60 --seat-cost 30.0

# 3. 지정 BigQuery 데이터세트/테이블 대상 JSON 출력
python diagnose.py --dataset ge_finops --table adoption_daily --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

설정값은 다음 5단계 우선순위로 확정된다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 GCP 프로젝트 ID | `--project` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `BQ_DATASET_ID` | BigQuery 적재 데이터세트명 | `--dataset` > `.env` > 기본값 `gemini_analytics` |
| `BQ_TABLE` | BigQuery 적재 테이블명 | `--table` > `.env` > 기본값 `user_adoption_metrics` |
| `INACTIVITY_DAYS_THRESHOLD` | 유휴 라이선스 미사용 판정 기준 일수 | `--threshold-days` > `.env` > 기본값 `30` |
| `SEAT_COST_USD` | 라이선스 1좌석당 월간 단가(USD) | `--seat-cost` > `.env` > 기본값 `30.0` |

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자(`--config`, `--dataset`, `--dry-run`, `--json`, `--project`, `--seat-cost`, `--table`, `--threshold-days`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 대상 리소스를 자동 확정한다. |
| **FR-02** | **BR-02** | **핵심 운영 지표 및 설정 상태 정밀 진단** | 사용자별 활성 일수, 프롬프트 횟수, 토큰 소비량을 집계하여 활동 등급(`High`, `Moderate`, `Low`, `Dormant`)을 분류하고 미사용 유휴 라이선스 회수 대상과 월간 절감액을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 부서별 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04, BR-05** | **직관적 콘솔 조치 가이드 및 리소스 정리 안내** | 파티셔닝/클러스터링이 적용된 BigQuery DDL, 4대 표준 라벨이 포함된 `bq mk` 명령어 및 Google Workspace 관리 콘솔 URL(Bare URL 표준)을 출력한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 실행 시 동일 디렉터리에 `report.md`를 자동 생성 및 덮어쓰기하며, 부서별 채택률 요약, 회수 권고 계정 목록, BigQuery DDL 및 Teardown 명령어를 포함한다.
- **스모크 테스트 검증**:
  - `python diagnose.py --help` 실행 시 종료 코드 0과 함께 전체 CLI 옵션이 출력되어야 한다.
  - `python diagnose.py --dry-run` 실행 시 외부 API 호출 없이 `sample-project-id` 가명으로 `report.md`가 정상 생성되어야 한다.

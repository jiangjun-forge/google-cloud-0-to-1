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

본 문서는 `gemini-enterprise-usage-by-account`의 기능 요구 사항(`FR-01`~`FR-05`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 공식 내장 로깅 안내(`FR-01`), BigQuery 파티션 필터 집계 SQL(`FR-02`), 결정론적 가상 실행(`FR-03`), 마크다운 리포트 생성(`FR-04`), 4대 표준 라벨링(`FR-05`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 5개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: BigQuery 권한 없이 내장 모의 집계 데이터와 가명 프로젝트(`sample-project-id`)로 종단간 실행을 확인한다.
  - **실환경 통합 검증**: BigQuery 감사 로그 데이터셋(`gemini_enterprise_logs`) 조회 및 기간 파라미터(`-d`) 반영을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (FR-* / NFR-*) | 테스트 케이스 (TC-*) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01** (공식 로깅 콘솔 안내) | **TC-02** | `diagnose.py`, `README.md` |
| **FR-02** (BigQuery 표준 집계 SQL) | **TC-02**, **TC-03**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-03** (결정론적 가상 실행 모드) | **TC-02**, **TC-03** | `diagnose.py` |
| **FR-04** (표준 마크다운 리포트 생성) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-05** (4대 필수 표준 라벨링 주입) | **TC-05** | `diagnose.py`, `README.md` |
| **NFR-01** (순수 Python 단일 실행) | **TC-01**, **TC-02** | `diagnose.py` |
| **NFR-02** (최소 IAM 권한 준수) | **TC-04** | `diagnose.py` |
| **NFR-03** (사내 식별 정보 비식별화) | **TC-02** | `diagnose.py`, `report.md` |
| **NFR-04** (4대 표준 리소스 라벨링) | **TC-05** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 인터페이스 및 도움말 계약
- **실행 명령 및 사전 조건**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 5개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `--dataset`, `-d`/`--days`)가 누락 없이 출력된다.

### TC-02: 가상 실행 종단간 집계 및 비식별화
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 BigQuery 호출 없이 0.5초 이내 종료 코드 0 반환, `sample-project-id` 가명과 표준 집계 SQL, 계정별 토큰 랭킹표가 포함된 `report.md`를 생성한다.

### TC-03: 분석 기간 파라미터 오버라이드
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run -d 14`
- **기대 결과 (Pass 기준)**: 최근 14일 기준 기간 필터(`_TABLE_SUFFIX`)가 터미널 출력과 `report.md`에 정확히 반영된다.

### TC-04: 실환경 BigQuery 감사 로그 집계
- **실행 명령 및 사전 조건**: `python diagnose.py -p <ID> --dataset gemini_enterprise_logs -d 7` (사전 조건: BigQuery 읽기 권한)
- **기대 결과 (Pass 기준)**: 읽기 전용 권한(`dataViewer`, `jobUser`)으로 집계 쿼리를 수행하고 결과를 출력한다.

### TC-05: 4대 표준 라벨링 준수 검증
- **실행 명령 및 사전 조건**: `report.md` 및 가이드 명령 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-usage-by-account`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 BigQuery 쿼리 없이 가상 분석 리포트 시뮬레이션 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 자동 감지 | Google Cloud 프로젝트 ID (미지정 시 활성 프로젝트 자동 감지) |
| `--dataset` | `str` | `BQ_DATASET_ID` 또는 `gemini_enterprise_logs` | BigQuery 대상 로그 데이터세트 ID |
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
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-04` BigQuery 집계 쿼리 정상 실행 확인.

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

# 테스트 설계서 (TDD): Cloud Run Compute CUD 약정 할인 최적화 및 권장 엔진 과소 약정 분석

본 문서는 `cloud-run-cud-optimizer`의 기능 요구 사항(`FR-01`~`FR-07`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-07`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-07`)은 `TC-01`~`TC-07`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-04`)은 `TC-NFR-01`~`TC-NFR-04`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 내장 시계열 데이터로 사전 최적화 점검, 최저 바닥선(Trough) 및 안전 마진 약정액, 콘솔 추천액 갭, 1년/3년 순 절감액, `report.md` 생성 및 `--json` 출력을 각각 단언한다.
- **비식별화 및 읽기 전용 안전성 검증**: 실제 CUD 구매 미수행, 비대화형 실행 무정지, 서울 리전 배치 및 가명 결제 계정/프로젝트 ID 유지 여부를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (계층형 환경 설정 탐색 및 분석 파라미터 확정) | **TC-01** | `--help` 7개 옵션 및 `--lookback-days`/`--safety-margin` 해석 검증 |
| **FR-02** (CPU 상시 할당, `min-instances`, 동시성 사전 최적화 점검) | **TC-02** | Cloud Run 사전 인프라 최적화 항목 진단 출력 검증 |
| **FR-03** (시계열 Trough 및 안전 마진 기반 최적 CUD 약정액 산출) | **TC-03** | 커스텀 기간(`120`일) 및 안전 마진(`0.80`) 기준 권장 약정액 재계산 검증 |
| **FR-04** (`--dry-run` 외부 무호출 스모크 테스트 모드) | **TC-04** | 외부 GCP API 호출 없이 1초 이내 종료 코드 `0` 완주 검증 |
| **FR-05** (`report.md` 자동 덮어쓰기 및 결제 콘솔 Bare URL 출력) | **TC-05** | `report.md` 자동 생성 및 Cloud Billing 결제 콘솔 Bare URL 포함 검증 |
| **FR-06** (`--json` 구조화 JSON 표준 출력) | **TC-06** | `--json` 표준 출력 유효 JSON 파싱 및 핵심 지출/약정 필드 검증 |
| **FR-07** (Cloud Run 최적화 가이드 내 4대 표준 라벨 주입) | **TC-07** | 출력 및 `report.md` 내 4대 표준 라벨 플래그 포함 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (읽기 전용 최소 IAM 권한 준수) | **TC-NFR-01** | 진단 실행 중 CUD 자동 구매 및 서비스 구성 미변경 검증 |
| **NFR-02** (비대화형 환경 무정지 호환성) | **TC-NFR-02** | 파이프 비대화형 입력(`echo ""`) 시 입력 대기 없이 종료 코드 `0` 반환 검증 |
| **NFR-03** (민감 정보 및 결제 계정 비식별화) | **TC-NFR-03** | `sample-project-id`, `012345-6789AB-CDEF01` 가명 유지 및 PII 0건 검증 |
| **NFR-04** (서울 리전 기본 Cloud Run 점검 배치) | **TC-NFR-04** | 기본 리전 `asia-northeast3` 배치 기준 반영 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 CLI 옵션 계약 및 파라미터 해석 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0`을 반환하며 7개 CLI 옵션(`--dry-run`, `--config`, `--project-id`, `--billing-account-id`, `--json`, `--lookback-days`, `--safety-margin`)과 기본값이 정상 출력된다.

### TC-02: Cloud Run 사전 인프라 최적화 상태 진단 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: CPU 상시 할당, 유휴 `min-instances`, 동시성 설정 등 사전 최적화 점검 결과가 리포트에 출력된다.

### TC-03: 시계열 최저 바닥선(Trough) 및 커스텀 안전 마진 약정액 산출 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --lookback-days 120 --safety-margin 0.80`
- **기대 결과 (Pass 기준)**: 120일 기간 및 80% 안전 마진 기준 최적 Compute Flexible CUD 약정액과 1년/3년 순 절감액이 재계산되어 반영된다.

### TC-04: 외부 무호출 가상 실행(`--dry-run`) 스모크 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 미구성 또는 오프라인 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 Cloud Billing 및 Monitoring API 호출 없이 1초 이내에 종료 코드 `0`으로 완주된다.

### TC-05: 마크다운 리포트(`report.md`) 자동 생성 및 결제 콘솔 URL 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 파일 확인
- **기대 결과 (Pass 기준)**: 스크립트 디렉터리 절대 경로에 `report.md`가 자동 생성(덮어쓰기)되며 결제 콘솔 Bare URL이 포함된다.

### TC-06: `--json` 구조화 JSON 표준 출력 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 시간당 지출, 권장 약정액, 예상 절감액 필드를 포함한다.

### TC-07: 4대 표준 리소스 라벨링 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=cloud-run-cud-optimizer`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 누락 없이 포함된다.

### TC-NFR-01: 읽기 전용 최소 IAM 권한 및 비파괴 실행 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실제 CUD 약정 구매 또는 Cloud Run 서비스 변경 API를 일절 호출하지 않는다.

### TC-NFR-02: 비대화형 파이프 입력 무정지 실행 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `not sys.stdin.isatty()` 감지 시 대화형 입력을 우회해 입력 대기(Hang) 없이 종료 코드 `0`을 반환한다.

### TC-NFR-03: 실환경 결제 계정, 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 및 `012345-6789AB-CDEF01` 가명이 유지되며 실환경 결제 계정, 프로젝트 ID 및 PII가 0건임을 확인한다.

### TC-NFR-04: 서울 리전(`asia-northeast3`) 기본 Cloud Run 점검 배치 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `report.md` 리전 설정 가이드 검사
- **기대 결과 (Pass 기준)**: Cloud Run 최적화 및 점검 기본 리전으로 `asia-northeast3`가 일관되게 반영된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 모의 데이터를 활용하여 실제 호출 없이 진단 로직을 사전 검증한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `--project-id` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 진단 대상 GCP 프로젝트 ID를 지정한다. |
| `--billing-account-id` | `str` | `BILLING_ACCOUNT_ID` 또는 `012345-6789AB-CDEF01` | 분석 대상 Cloud Billing 계정 ID를 지정한다. |
| `--json` | `bool` (플래그) | `False` | 진단 및 약정 산출 결과를 JSON 형식으로 표준 출력한다. |
| `--lookback-days` | `int` | `90` | 사용량 시계열 분석 기간을 일 단위로 지정한다. |
| `--safety-margin` | `float` | `0.85` | 최저 바닥선(Trough) 대비 안전 마진 계수(`0.5` ~ `0.95`)를 지정한다. |

### 테스트 조합 호출 예시

```bash
# 1. 120일 시계열 기준 보수적 안전 마진(0.80)을 적용한 CUD 약정액 산출
python diagnose.py --project-id my-prod-project --lookback-days 120 --safety-margin 0.80

# 2. 특정 결제 계정 기준 분석 결과를 JSON으로 출력하여 FinOps 파이프라인 연동
python diagnose.py --billing-account-id 012345-6789AB-CDEF01 --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 가명 결제 계정(`012345-6789AB-CDEF01`), 모의 90일 Cloud Run 시계열 지출 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-07** 및 **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 결제 계정 ID, 프로젝트 ID, PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경에서 무정지 실행 및 읽기 전용 경계 유지.

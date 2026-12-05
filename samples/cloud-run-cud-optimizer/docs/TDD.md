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

본 문서는 `cloud-run-cud-optimizer`의 기능 요구 사항(`FR-01`~`FR-05`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--lookback-days`, `--safety-margin`, `--billing-account-id`, `--json`, `--project-id` 인자 파싱을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 내장 시계열 데이터로 최저 바닥선(Trough), 안전 마진 약정액, 콘솔 추천액 갭 및 1년/3년 순 절감액 산출을 1초 이내에 검증한다.
- **자동화 JSON 출력 및 비식별화 검증**: `--json` 파이프라인 호환, 비대화형 실행 무정지 및 가명 결제 계정/프로젝트 ID 유지 여부를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **TC-01**, **TC-03** | `--help` 및 커스텀 `--lookback-days`/`--safety-margin` 해석 확인 |
| **FR-02** (핵심 운영 지표 및 사전 최적화 정밀 진단) | **TC-02**, **TC-03** | 바닥선(Trough) 대비 안전 마진 약정액 및 1년/3년 절감액 계산 확인 |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-02**, **TC-04** | 1초 내 종료 코드 `0`, `report.md` 및 `--json` 구조화 출력 확인 |
| **FR-04**, **FR-05** (콘솔 가이드 및 4대 라벨링) | **TC-05** | 결제 콘솔 Bare URL, 사전 최적화 체크리스트 및 4대 표준 라벨 확인 |
| **NFR-01**~**NFR-04** (최소 IAM, 비대화형, 비식별화, 라벨) | **TC-02**, **TC-05**, **TC-06** | 비파괴 실행, 비대화형 파이프 호환, 가명화 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 7개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 최적 CUD 약정액 산출 검증
- **검증 대상**: `FR-02`, `FR-03`, `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 1초 내 종료 코드 `0` 반환, 바닥선 대비 85% 권장 약정액 및 절감액 비교 출력 및 `report.md` 생성

### TC-03: 분석 기간 및 안전 마진 커스텀 옵션 검증
- **검증 대상**: `FR-01`, `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --lookback-days 120 --safety-margin 0.80`
- **기대 결과 (Pass 기준)**: 120일 기간 및 80% 안전 마진 기준 권장 약정액 재계산 반영

### TC-04: JSON 구조화 출력 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 시간당 지출, 권장 약정액, 절감액 필드 포함

### TC-05: 비식별화, 4대 표준 라벨링 및 결제 콘솔 URL 검증
- **검증 대상**: `FR-04`, `FR-05`, `NFR-03`, `NFR-04`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 가명(`sample-project-id`, `012345-6789AB-CDEF01`) 유지, 4대 표준 라벨 및 결제 콘솔 URL 포함

### TC-06: 비대화형 파이프 입력 방어 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`, `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환 및 실제 CUD 구매 미수행 확인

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
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 결제 계정 ID, 프로젝트 ID, PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경에서 무정지 실행 및 읽기 전용 경계 유지.

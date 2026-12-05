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

# 테스트 설계서 (TDD): Gemini API 비용 및 쿼터 임계치 실시간 경보 자동화 (`gemini-quota-cost-alert`)

본 문서는 `gemini-quota-cost-alert`의 기능 요구 사항(`FR-01`~`FR-05`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 계층형 환경 설정 및 자동 탐지(`FR-01`), 예산/Pub/Sub/Cloud Functions 정밀 진단(`FR-02`), 결정론적 가상 실행(`FR-03`), 조치 가이드 및 `report.md` 생성(`FR-04`), 4대 표준 라벨링(`FR-05`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 6개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: 실제 과금이나 서비스 중단 없이 표준 예산 초과 JSON 페이로드와 차단 Cloud Functions 코드 출력을 확인한다.
  - **실환경 통합 검증**: Cloud Billing 결제 계정, Cloud Pub/Sub 주제, Cloud Functions 2세대 구성 상태 점검을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **TC-01**, **TC-03** | `diagnose.py` |
| **FR-02** (예산, Pub/Sub, Functions 상태 정밀 진단) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-04** (콘솔 조치 가이드 및 리포트 자동 생성) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-05** (4대 필수 표준 라벨링 주입) | **TC-05** | `diagnose.py`, `report.md` |
| **NFR-01** (최소 IAM 권한 준수) | **TC-04** | `diagnose.py` |
| **NFR-02** (비대화형 환경 호환성) | **TC-02**, **TC-03** | `diagnose.py` |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-02** | `diagnose.py`, `report.md` |
| **NFR-04** (4대 표준 리소스 라벨링) | **TC-05** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 인터페이스 및 도움말 계약
- **실행 명령 및 사전 조건**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 6개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `-b`/`--billing-account`, `--budget-name`, `-t`/`--topic`)가 누락 없이 출력된다.

### TC-02: 가상 실행 종단간 시뮬레이션 및 비식별화
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 이내 종료 코드 0 반환, `sample-project-id` 및 가명 결제 계정 기반 예산 초과 JSON 페이로드와 차단 Cloud Functions 코드가 포함된 `report.md`를 생성한다.

### TC-03: 커스텀 주제 및 예산 규칙명 오버라이드
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run -t prod-gemini-cost-alerts --budget-name prod-cap`
- **기대 결과 (Pass 기준)**: 지정된 Pub/Sub 주제명과 예산 규칙명이 터미널 출력과 `report.md`에 정확히 반영된다.

### TC-04: 실환경 결제 계정 및 파이프라인 점검
- **실행 명령 및 사전 조건**: `python diagnose.py -p <ID> -b <BILLING_ID>` (사전 조건: `roles/billing.viewer` 이상)
- **기대 결과 (Pass 기준)**: Cloud Billing 연동 상태와 Pub/Sub, Cloud Functions 구성 등급(`PASS`/`WARN`/`FAIL`)을 출력한다.

### TC-05: 4대 표준 라벨링 준수 검증
- **실행 명령 및 사전 조건**: `report.md` 및 배포 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-quota-cost-alert`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

실행 진입점: `python diagnose.py [OPTIONS]`

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (flag) | `False` | 실제 GCP 자원 생성 및 호출 없이 가상 시뮬레이션 모드로 실행한다 |
| `--config` | `bool` (flag) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 자동 감지 | GCP 프로젝트 ID (미지정 시 `gcloud` 활성 프로젝트 자동 감지) |
| `-b`, `--billing-account` | `str` | `BILLING_ACCOUNT_ID` 또는 자동 조회 | Cloud Billing 계정 ID (미지정 시 프로젝트 연동 계정 자동 조회) |
| `--budget-name` | `str` | `gemini-budget-alert` | 예산 경보 규칙 이름 (`BUDGET_NAME` 환경 변수 오버라이드) |
| `-t`, `--topic` | `str` | `gemini-cost-alerts` | Cloud Pub/Sub 알림 주제 이름 (`PUBSUB_TOPIC` 환경 변수 오버라이드) |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 시뮬레이션 실행 (권한 및 과금 없이 페이로드 및 차단 구조 검증)
python diagnose.py --dry-run

# 2. 특정 프로젝트와 결제 계정을 지정해 실시간 파이프라인 점검
python diagnose.py --project sample-project-id --billing-account 012345-6789AB-CDEF01

# 3. 커스텀 Pub/Sub 주제와 예산 규칙 이름으로 검증 실행
python diagnose.py -p sample-project-id -t prod-gemini-cost-alerts --budget-name prod-gemini-monthly-cap

# 4. 대화형 설정 마법사로 .env 구성 후 기본 실행
python diagnose.py --config && python diagnose.py
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **모의 데이터**: `--dry-run` 실행 시 가명 프로젝트 `sample-project-id`와 가명 결제 계정 `012345-6789AB-CDEF01`을 사용하여 실제 과금 및 서비스 중단 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 생성된 `report.md`에 실환경 결제 계정 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-04` 파이프라인 구성 상태 점검 정상 동작 확인.

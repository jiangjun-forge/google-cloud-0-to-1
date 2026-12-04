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

# 기술 상세 설계서 (TDD): Gemini API 비용 및 쿼터 임계치 실시간 경보 자동화 (`gemini-quota-cost-alert`)

본 문서는 `gemini-quota-cost-alert`의 요구 사항 추적성, CLI 호출 옵션 상세, 환경 변수 폴백 규격 및 기능 구현 명세를 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md), 시스템 아키텍처와 비기능 규약은 [SDD](SDD.md)를 참조한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` |
| **BR-02** (예산 및 Pub/Sub/Functions 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` |
| **BR-03** (가상 실행 스모크 테스트 지원) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` |
| **BR-04** (서킷 브레이커 조치 가이드 및 리포트) | **NFR-04** (표준 리소스 라벨링) | **FR-04** (직관적 콘솔 조치 가이드 및 리포트 자동 생성) | `diagnose.py`, `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-04** (표준 리소스 라벨링) | **FR-05** (사내 거버넌스 4대 필수 표준 라벨링 주입) | `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

실행 진입점: `python diagnose.py [OPTIONS]`

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (flag) | `False` | 실제 GCP 자원 생성 및 호출 없이 가상 시뮬레이션 모드로 실행한다 |
| `--config` | `bool` (flag) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 자동 감지 | GCP 프로젝트 ID (미지정 시 `gcloud` 활성 프로젝트 자동 감지) |
| `-b`, `--billing-account` | `str` | `BILLING_ACCOUNT_ID` 또는 자동 조회 | Cloud Billing 계정 ID (미지정 시 프로젝트 연동 계정 자동 조회) |
| `--budget-name` | `str` | `gemini-budget-alert` | 예산 경보 규칙 이름 (`BUDGET_NAME` 환경 변수 오버라이드) |
| `-t`, `--topic` | `str` | `gemini-cost-alerts` | Cloud Pub/Sub 알림 주제 이름 (`PUBSUB_TOPIC` 환경 변수 오버라이드) |

### 실전 호출 예시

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

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 GCP 프로젝트 ID | 미지정 시 `gcloud config get-value project` 자동 감지 |
| `BILLING_ACCOUNT_ID` | 대상 Cloud Billing 결제 계정 ID | 미지정 시 프로젝트 연결 결제 계정 자동 조회 |
| `BUDGET_AMOUNT` | 월간 예산 임계 금액 (USD) | 미지정 시 시뮬레이션 기준 금액 적용 |
| `ALERT_THRESHOLD` | 예산 경보 발동 임계 비율 | 미지정 시 기본 임계치(0.9 / 1.0) 적용 |
| `PUBSUB_TOPIC` | 예산 초과 이벤트 수신 Cloud Pub/Sub 주제명 | `gemini-cost-alerts` |
| `BUDGET_NAME` | Cloud Billing 예산 규칙 표시 이름 | `gemini-budget-alert` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자(`--billing-account`, `--budget-name`, `--config`, `--dry-run`, `--project`, `--topic`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트 및 대상 리소스를 자동 확정한다. |
| **FR-02** | **BR-02** | **핵심 운영 지표 및 설정 상태 정밀 진단** | 대상 GCP 리소스의 메타데이터, 예산 알림 규칙, Cloud Pub/Sub 주제 및 Cloud Functions 구성 상태를 수집하여 정상(`PASS`), 주의(`WARN`), 위험(`FAIL`) 등급을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 표준 예산 초과 이벤트 페이로드를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04** | **직관적 콘솔 조치 가이드 및 리포트 자동 생성** | 진단 결과 하단에 Google Cloud 콘솔 조치 URL(Bare URL 표준), Cloud Functions 자동 차단 Python 핸들러 및 배포 CLI 명령어를 출력하고 복습용 리포트(`report.md`)를 자동 생성 및 갱신한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 표준 라벨링 주입** | Cloud Pub/Sub 주제, Cloud Functions 및 클라우드 리소스 생성 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 스크립트 실행 디렉터리 절대 경로에 `report.md`를 자동 생성(덮어쓰기)하며, 결제 계정 연동 상태, 가상 예산 초과 JSON 페이로드, 자동 차단 Cloud Functions 2세대 코드, 배포 CLI 및 Teardown 절차를 포함한다.
- **스모크 검증**: `python diagnose.py --help`로 전체 옵션 노출을 확인하고, `python diagnose.py --dry-run`이 외부 네트워크 호출 없이 종료 코드 `0`으로 완료되는지 검증한다.

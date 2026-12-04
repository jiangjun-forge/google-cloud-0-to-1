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

# 기술 상세 설계서 (TDD): Gemini Enterprise 추가 과금 방어 및 비인가 API 호출 차단 가드 (gemini-enterprise-overage-guard)

본 문서는 Gemini Enterprise 일일 풀링 쿼터 초과 쓰로틀링과 Google AI Studio 기반 섀도우 과금 누수, 계열사 결제 권한(Billing RBAC) 남용을 진단 및 처방하는 `gemini-enterprise-overage-guard`의 CLI 옵션, 환경 변수, 기능 구현 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 토폴로지와 시퀀스 및 비기능 거버넌스 규약은 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (BR-*) | SDD (NFR-*) | TDD (FR-*) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (GE Overage 및 일일 쿼터 분석) | **NFR-02** (크로스 플랫폼 단일 실행) | **FR-01** (Gemini Enterprise Overage 및 일일 쿼터 분석) | `diagnose.py` |
| **BR-02** (Google AI Studio API 키 발급 차단) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (Google AI Studio API 키 발급 차단 점검) | `diagnose.py` |
| **BR-03** (Generative Language API 비활성화) | **NFR-01** (최소 IAM 권한 준수) | **FR-03** (Generative Language API 비활성화 점검) | `diagnose.py` |
| **BR-04** (계열사 Billing RBAC 권한 통제) | **NFR-03** (민감 정보 비식별화) | **FR-04** (계열사 IT 관리자 결제 권한 검증) | `diagnose.py` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-04** (4대 표준 리소스 라벨링) | **FR-05** (4대 필수 표준 라벨링 주입) | `diagnose.py`, `report.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 모의 데이터를 활용하여 실제 호출 없이 진단 로직 사전 검증 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project-id` | `str` | `PROJECT_ID` 또는 자동 감지 | 진단 대상 GCP 프로젝트 ID (미지정 시 활성 프로젝트 감지) |
| `--alert-threshold` | `int` | `ALERT_THRESHOLD_PERCENT` 또는 `80` | 예산 알림 임계치 백분율 (%) |
| `--billing-account-id` | `str` | `BILLING_ACCOUNT_ID` 또는 `012345-6789AB-CDEF01` | Cloud Billing 계정 ID |
| `--json` | `bool` (플래그) | `False` | 진단 결과를 JSON 형식으로 표준 출력 |
| `--spend-cap-usd` | `float` | `SPEND_CAP_USD` 또는 `1000.0` | 월간 오버리지 지출 한도 상한선 (USD 단위) |

### 실전 호출 예시

```bash
# 1. 특정 프로젝트와 결제 계정 대상 월간 지출 상한 $2,500 기준 감사
python diagnose.py --project-id my-gcp-project --billing-account-id 01ABCD-23EFGH-45IJKL --spend-cap-usd 2500

# 2. 예산 알림 임계치를 70%로 강화하여 JSON 포맷 출력
python diagnose.py --alert-threshold 70 --json

# 3. 실제 API 호출 없이 모의 데이터로 4대 방어 처방 및 JSON 출력 검증
python diagnose.py --dry-run --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | `--project-id` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `BILLING_ACCOUNT_ID` | Cloud Billing 계정 ID | `--billing-account-id` 미지정 시 참조, 모의 기본값 `012345-6789AB-CDEF01` |
| `SPEND_CAP_USD` | 월간 오버리지 지출 상한선 (USD) | `--spend-cap-usd` 미지정 시 참조, 기본값 `1000.0` |
| `ALERT_THRESHOLD_PERCENT` | 예산 경보 임계치 백분율 (%) | `--alert-threshold` 미지정 시 참조, 기본값 `80` |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **Gemini Enterprise Overage 및 일일 쿼터 분석** | 에디션별 일일 풀링 쿼터 소진율을 평가하고 Toggle OFF 유지 여부를 진단하여 `PASS`, `WARN`, `FAIL` 등급을 산출한다. |
| **FR-02** | **BR-02** | **Google AI Studio API 키 발급 차단 점검** | 프로젝트 및 조직 단위 조직 정책(`constraints/gcp.restrictServiceUsage`)에서 `apikeys.googleapis.com` 차단 여부를 검증한다. |
| **FR-03** | **BR-03** | **Generative Language API 비활성화 점검** | 계열사 프로젝트 내 `generativelanguage.googleapis.com` 활성화 상태를 점검하여 즉시 비활성화 명령어를 처방한다. |
| **FR-04** | **BR-04** | **계열사 IT 관리자 결제 권한(Billing RBAC) 검증** | IAM 정책에서 `roles/billing.admin` 및 `roles/billing.user` 과다 부여 여부를 탐지하고 Cloud Identity OU 맞춤 역할을 처방한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 표준 라벨링 주입** | Cloud Billing 예산 알림, 조직 정책 태그 및 클라우드 리소스 생성 시 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-overage-guard`, `env=sample`, `created-by=customer-engineer`)을 반영한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 리포트 (`report.md`)**: 실행 시 현재 디렉터리에 자동 생성 및 덮어쓰기되며, 에디션별 쿼터 소진율, AI Studio 차단 조직 정책 명령어, API 비활성화 스크립트 및 계열사 Billing RBAC 교정 가이드를 포함한다.
- **검증 절차**:
  - `python diagnose.py --help`: 전체 7개 CLI 플래그와 도움말 출력 정상 확인
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 종료 코드 0 반환 및 가명(`sample-project-id`) 기반 `report.md` 생성 확인

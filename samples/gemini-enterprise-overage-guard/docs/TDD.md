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

# 테스트 설계서 (TDD): Gemini Enterprise 추가 과금 방어 및 비인가 API 호출 차단 가드 (`gemini-enterprise-overage-guard`)

본 문서는 `gemini-enterprise-overage-guard`의 기능 요구 사항(`FR-01`~`FR-07`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-07`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--billing-account-id`, `--spend-cap-usd`, `--alert-threshold`, `--json`, `--project-id` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 Billing/OrgPolicy API 호출 없이 Overage 토글, AI Studio API 키 차단, `generativelanguage.googleapis.com` 비활성화, Billing RBAC 4대 진단을 1초 이내에 검증한다.
- **JSON 출력 및 비식별화 검증**: `--json` 파이프라인 호환, 비대화형 실행 무정지 및 가명(`sample-project-id`, `012345-6789AB-CDEF01`) 유지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **FR-01** (GE Overage 토글, 일일 쿼터 및 Spend Cap 분석) | **TC-01** | `--spend-cap-usd 2500 --alert-threshold 70` Overage 진단 확인 |
| **FR-02** (`restrictServiceUsage` API 키 제한 점검) | **TC-02** | `apikeys.googleapis.com` 제한 여부 판정 확인 |
| **FR-03** (`generativelanguage.googleapis.com` 활성 점검) | **TC-03** | Generative Language API 비활성화 판정 확인 |
| **FR-04** (결제 계정 IAM 과다 권한 검증) | **TC-04** | `billing.admin`/`billing.user` 탐지 및 OU 역할 처방 확인 |
| **FR-05** (복구 CLI 합성 및 `report.md` 저장) | **TC-05** | `report.md` 생성 및 4단계 방어 `gcloud` 명령 포함 확인 |
| **FR-06** (`--json` 구조화 표준 출력) | **TC-06** | `--dry-run --json` 유효한 JSON 파싱 및 4대 항목 확인 |
| **FR-07** (예산 알림 및 리소스 4대 표준 라벨 주입) | **TC-07** | 처방 명령어 내 4대 표준 라벨 플래그 포함 확인 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **NFR-01** (최소 IAM 권한 준수) | **TC-NFR-01** | 읽기 전용 실행 및 조직 정책, API 미변경 확인 |
| **NFR-02** (크로스 플랫폼 단일 실행 및 비대화형 호환) | **TC-NFR-02** | `--help` 7개 옵션 출력 및 빈 파이프 무정지 종료 확인 |
| **NFR-03** (가상 실행 및 민감 정보 비식별화) | **TC-NFR-03** | 가명(`sample-project-id`, `012345-6789AB-CDEF01`) 및 PII 0건 확인 |
| **NFR-04** (기본 리전 및 Bare URL 규약 준수) | **TC-NFR-04** | Bare URL 괄호 병기 및 `asia-northeast3` 표준 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: Gemini Enterprise Overage, 일일 쿼터 및 Spend Cap 분석 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --spend-cap-usd 2500 --alert-threshold 70`
- **기대 결과 (Pass 기준)**: 월간 지출 상한 `$2,500`, 경보 임계치 `70%` 및 Overage Toggle 리스크 판정 정상 출력

### TC-02: Google AI Studio API 키 발급 차단 조직 정책 점검 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `constraints/gcp.restrictServiceUsage`의 `apikeys.googleapis.com` 제한 상태 판정 출력

### TC-03: Generative Language API 비활성화 점검 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `generativelanguage.googleapis.com` 활성화 여부 판정 및 `services disable` 처방 출력

### TC-04: 계열사 IT 관리자 결제 권한(Billing RBAC) 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `roles/billing.admin`, `roles/billing.user` 과다 바인딩 탐지 및 Cloud Identity OU 맞춤 역할 권고 출력

### TC-05: 4단계 복구 명령어 및 `report.md` 자동 생성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `report.md` 생성 및 조직 정책 적용, API 비활성화, OU 권한 조정 `gcloud` 명령 포함 확인

### TC-06: 자동화 파이프라인용 JSON 구조화 출력 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 4대 과금 방어 항목 및 상태 포함

### TC-07: 예산 알림 및 조직 정책 4대 표준 라벨 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-overage-guard`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-NFR-01: 최소 IAM 권한 및 비파괴 안전성 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 읽기 전용 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실제 조직 정책, 결제 권한, 서비스 활성화 상태를 변경하지 않고 읽기 진단과 처방만 수행

### TC-NFR-02: 크로스 플랫폼 단일 실행 및 비대화형 파이프 방어 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: Python 3 실행 환경 및 비대화형 표준 입력
- **실행 명령**: `python diagnose.py --help && echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 7개 CLI 옵션 정상 출력 및 입력 대기(Hang) 없이 종료 코드 `0` 반환

### TC-NFR-03: 결정론적 가상 실행 및 민감 정보 비식별화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: 1초 내 종료, `sample-project-id`, `012345-6789AB-CDEF01` 가명 유지 및 실환경 결제 계정, PII 0건 확인

### TC-NFR-04: 기본 리전 및 Bare URL 규약 준수 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 링크 및 리전 검사
- **기대 결과 (Pass 기준)**: 모든 외부 참조 링크의 Bare URL 괄호 병기 및 일반 인프라 `asia-northeast3` 표준 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 모의 데이터를 활용하여 실제 호출 없이 진단 로직 사전 검증 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project-id` | `str` | `PROJECT_ID` 또는 자동 감지 | 진단 대상 GCP 프로젝트 ID (미지정 시 활성 프로젝트 감지) |
| `--alert-threshold` | `int` | `ALERT_THRESHOLD_PERCENT` 또는 `80` | 예산 알림 임계치 백분율 (%) |
| `--billing-account-id` | `str` | `BILLING_ACCOUNT_ID` 또는 `012345-6789AB-CDEF01` | Cloud Billing 계정 ID |
| `--json` | `bool` (플래그) | `False` | 진단 결과를 JSON 형식으로 표준 출력 |
| `--spend-cap-usd` | `float` | `SPEND_CAP_USD` 또는 `1000.0` | 월간 오버리지 지출 한도 상한선 (USD 단위) |

### 테스트 조합 호출 예시

```bash
# 1. 특정 프로젝트와 결제 계정 대상 월간 지출 상한 $2,500 기준 감사
python diagnose.py --project-id my-gcp-project --billing-account-id 01ABCD-23EFGH-45IJKL --spend-cap-usd 2500

# 2. 예산 알림 임계치를 70%로 강화하여 JSON 포맷 출력
python diagnose.py --alert-threshold 70 --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 가명 결제 계정(`012345-6789AB-CDEF01`), 모의 Overage/RBAC 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-07**, **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 결제 계정 ID, 프로젝트 ID, PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

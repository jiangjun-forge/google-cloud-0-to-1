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

# 테스트 설계서 (TDD): 혁신 금융 서비스 규제 준수 보안 경계 진단 가이드 (korea-regulatory-perimeter-guard)

본 문서는 `korea-regulatory-perimeter-guard`의 기능 요구 사항(`FR-01`~`FR-10`)과 비기능 요구 사항(`NFR-01`~`NFR-05`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 9대 금융 규제 기술 통제(`FR-01`~`FR-09`: VPC-SC, 웹 검색 격리, 5년 Bucket Lock, CMEK, Audit Logs, Model Armor, SDP, SA 키 차단, TLS 1.2+), 4대 표준 라벨링(`FR-10`) 및 비기능 규약(`NFR-01`~`NFR-05`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 7개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP 호출 없이 9대 금융 규제 판정 표와 `gcloud` 복구 명령어가 담긴 `report.md` 생성을 확인한다.
  - **CI/CD 게이트 종료 코드 검증 (`--fail-on-violation`)**: 미달(`FAIL`) 항목 존재 시 종료 코드 `1` 반환 동작을 확인한다.
  - **실환경 비파괴 감사 검증**: 읽기 전용 IAM 권한으로 9대 규제 통제를 실측 점검한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01** (VPC-SC 보안 경계 내 Vertex AI 보호) | **TC-01** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-02** (VPC-SC 내부 실시간 웹 검색 격리) | **TC-02** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-03** (Cloud Storage 5년 Bucket Lock 및 보존) | **TC-03** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-04** (자체 관리 암호화 키 CMEK 전면 적용) | **TC-04** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-05** (데이터 접근 감사 로그 `DATA_READ`/`DATA_WRITE`) | **TC-05** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-06** (Model Armor 실시간 프롬프트 인젝션 방어) | **TC-06** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-07** (SDP 개인 신용 정보 가명 처리 템플릿) | **TC-07** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-08** (서비스 계정 키 발급 차단 및 WIF 강제) | **TC-08** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-09** (전송 구간 고강도 암호화 TLS 1.2+ 강제) | **TC-09** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-10** (사내 거버넌스 4대 필수 라벨링 적용) | **TC-10** | `diagnose.py`, `README.md` |
| **NFR-01** (비파괴성 및 안전성 확보) | **TC-NFR-01** | `diagnose.py` (`run_gcloud_json`) |
| **NFR-02** (모의 실행 `--dry-run` 및 복원력) | **TC-NFR-02** | `diagnose.py`, `report.md` |
| **NFR-03** (실행 성능) | **TC-NFR-03** | `diagnose.py` |
| **NFR-04** (민감 정보 비식별화) | **TC-NFR-04** | `diagnose.py`, `report.md` |
| **NFR-05** (리포트 절대 경로 저장 보장) | **TC-NFR-05** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: VPC-SC 보안 경계 내 Vertex AI 보호 감사 검증
- **검증 대상**: `FR-01`
- **사전 조건**: `roles/accesscontextmanager.reader` 보유 환경(또는 `--dry-run` 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -l asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: 서비스 경계의 `restrictedServices` 내 `aiplatform.googleapis.com` 포함 여부에 따라 `[PASS]`/`[FAIL]`이 판정되고 복구 CLI가 출력된다.

### TC-02: 웹 검색 Grounding 격리 및 DMZ 분리 권고 검증
- **검증 대상**: `FR-02`
- **사전 조건**: Python 3.11+ 공용 가상 환경.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: VPC-SC 내부 외부 검색 호출 시 Egress 차단 위험을 감지하고 DMZ 비동기 분리 아키텍처를 `[WARN]`으로 권고한다.

### TC-03: Cloud Storage 5년 불변 보존(Bucket Lock) 감사 검증
- **검증 대상**: `FR-03`
- **사전 조건**: 감사 버킷 조회 권한 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> --audit-bucket <BUCKET>` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: `retention_period >= 157680000` 및 `is_locked == true` 충족 여부에 따라 `[PASS]`/`[WARN]`/`[FAIL]`을 판정한다.

### TC-04: Cloud KMS CMEK 바인딩 감사 검증
- **검증 대상**: `FR-04`
- **사전 조건**: 대상 버킷 및 KMS 키 경로 지정 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> --audit-bucket <BUCKET> --kms-key <KEY_PATH>` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: `default_kms_key_name`과 활성 서울 리전 CMEK 키 일치 여부에 따라 `[PASS]`/`[FAIL]`을 판정한다.

### TC-05: 데이터 접근 감사 로그(`DATA_READ`/`DATA_WRITE`) 점검 검증
- **검증 대상**: `FR-05`
- **사전 조건**: `roles/logging.viewer` 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -l asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: 프로젝트 IAM `auditConfigs` 내 `DATA_READ`와 `DATA_WRITE` 동시 활성화 여부를 `[PASS]`/`[FAIL]`로 판정한다.

### TC-06: Model Armor 실시간 프롬프트 인젝션 방어 감사 검증
- **검증 대상**: `FR-06`
- **사전 조건**: Model Armor 조회 권한 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -l asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: 대상 리전 활성 Model Armor 템플릿 존재 여부를 `[PASS]`/`[FAIL]`로 판정한다.

### TC-07: Sensitive Data Protection(SDP) 가명 처리 템플릿 감사 검증
- **검증 대상**: `FR-07`
- **사전 조건**: `roles/dlp.inspectTemplatesReader` 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -l asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: 대상 리전 SDP 검사 템플릿 존재 및 한국 개인 신용 정보 규칙 등록 여부를 `[PASS]`/`[WARN]`으로 판정한다.

### TC-08: 서비스 계정 키 발급 차단(`iam.disableServiceAccountKeyCreation`) 감사 검증
- **검증 대상**: `FR-08`
- **사전 조건**: `roles/orgpolicy.policyViewer` 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -l asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: 조직 정책 `enforce: true` 설정 여부와 CI/CD 게이트(`--fail-on-violation` 시 위반 감지 종료 코드 `1`) 동작을 확인한다.

### TC-09: 전송 구간 TLS 1.2+ 고강도 SSL 정책 감사 검증
- **검증 대상**: `FR-09`
- **사전 조건**: `roles/compute.viewer` 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -l asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: `minTlsVersion`이 `TLS_1_2` 또는 `TLS_1_3`인 커스텀 SSL 정책 식별 여부를 `[PASS]`/`[WARN]`으로 판정한다.

### TC-10: 사내 거버넌스 4대 필수 라벨링 적용 검증
- **검증 대상**: `FR-10`
- **사전 조건**: 진단 실행 후 생성된 `report.md` 및 `README.md` 존재.
- **실행 명령**: `report.md`, `README.md`, `diagnose.py` 내 인프라 라벨링 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=korea-regulatory-perimeter-guard`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

### TC-NFR-01: 비파괴성, 최소 IAM 권한 및 Fail-Safe 예외 격리 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 읽기 전용 IAM 권한만 보유하거나 일부 API가 비활성화된 테스트 환경.
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -l asia-northeast3 --audit-bucket <BUCKET>`
- **기대 결과 (Pass 기준)**: 클라우드 리소스를 변경하지 않고 9대 항목을 실측 감사하며, 개별 API 권한 부족 시 `run_gcloud_json` 폴백으로 중단 없이 완료된다.

### TC-NFR-02: 모의 실행(`--dry-run`), CLI 계약 및 비대화형 호환성 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: GCP 인증 없는 비대화형 쉘 환경(`isatty() == False`).
- **실행 명령**: `python diagnose.py --help` 및 `python diagnose.py --dry-run < /dev/null` 및 `python diagnose.py --dry-run --fail-on-violation`
- **기대 결과 (Pass 기준)**: `--help`에서 7개 플래그(`--dry-run`, `--config`, `-p`/`--project`, `--audit-bucket`, `--fail-on-violation`, `--kms-key`, `-l`/`--location`)가 출력되고, `--dry-run`은 입력 대기 없이 종료 코드 0, `--fail-on-violation`은 위반 감지 시 종료 코드 `1`을 반환한다.

### TC-NFR-03: 9대 금융 규제 경량 실행 성능 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: Python 3.11+ 공용 가상 환경.
- **실행 명령**: `python diagnose.py --dry-run` 실행 시간 측정
- **기대 결과 (Pass 기준)**: 9대 규제 판정 및 `report.md` 생성이 지연 없이 1초 이내 종료 코드 0으로 완료된다.

### TC-NFR-04: 민감 정보 비식별화 및 Bare URL 보안 규약 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: `--dry-run` 실행 후 생성된 `report.md` 존재.
- **실행 명령**: `report.md` 및 `diagnose.py` 정적 패턴 검사
- **기대 결과 (Pass 기준)**: 실제 사내 사명, 프로젝트 ID, 내부 도메인 및 PII 잔존 0건이며 가명(`sample-project-id`, `example-fsi-corp`)과 Bare URL `( https://... )` 표준만 사용된다.

### TC-NFR-05: 리포트 절대 경로 저장 보장 검증
- **검증 대상**: `NFR-05`
- **사전 조건**: 스크립트 디렉터리 외부 작업 디렉터리(예: `/tmp`)에서 실행하는 환경.
- **실행 명령**: `cd /tmp && python <SAMPLE_DIR>/diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실행 `cwd`(`/tmp`)와 무관하게 `<SAMPLE_DIR>/report.md` 절대 경로에 리포트가 정확히 저장된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 GCP API 호출 없이 모의 가상 데이터로 9대 금융 규제를 스모크 테스트한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 진단 대상 Google Cloud 프로젝트 ID. |
| `--audit-bucket` | `str` | `AUDIT_BUCKET_NAME` 또는 자동 탐지 | FSI 감사 로그 및 AI 입출력 저장용 Cloud Storage 버킷 이름. |
| `--fail-on-violation` | `bool` (`store_true`) | `False` | 규제 미달(`FAIL`) 항목 발견 시 종료 코드 `1`을 반환한다 (CI/CD 게이트용). |
| `--kms-key` | `str` | `KMS_KEY_NAME` 또는 자동 탐지 | 검증 대상 고객 관리 암호화 키(CMEK) 리소스 경로. |
| `-l`, `--location` | `str` | `LOCATION` 또는 `asia-northeast3` | 검사 대상 인프라 리전 (기본값: `asia-northeast3`). |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 모의 데이터로 9대 금융 규제 보안 경계 진단 시뮬레이션
python diagnose.py --dry-run

# 2. 특정 금융 프로젝트의 감사 버킷과 CMEK 키를 지정하여 실측 감사
python diagnose.py --project my-fsi-project --location asia-northeast3 --audit-bucket my-fsi-audit-logs --kms-key projects/my-fsi-project/locations/asia-northeast3/keyRings/fsi-ring/cryptoKeys/cmek-key

# 3. CI/CD 배포 파이프라인에서 규제 미달(FAIL) 발견 시 빌드 차단
python diagnose.py -p my-fsi-project --fail-on-violation
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `gcloud` CLI 인증 상태 (`--dry-run` 시 불필요).
- **모의 데이터**: `--dry-run` 실행 시 결정론적 모의 규제 데이터와 가명 프로젝트 `sample-project-id`를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-10`, `TC-NFR-01`~`TC-NFR-05` 전 항목 100% 통과 (`--fail-on-violation` 위반 감지 시 기대 종료 코드 `1`).
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-01`~`TC-09`, `TC-NFR-01` 비파괴 9대 규제 감사 정상 동작 확인.

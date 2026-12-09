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

# 테스트 설계서 (TDD): 국가 핵심 기술(NCT) 생성형 AI 보안 통제 및 데이터 주권 진단기 (korea-nct-compliance-checker)

본 문서는 `korea-nct-compliance-checker`의 기능 요구 사항(`FR-01`~`FR-08`)과 비기능 요구 사항(`NFR-01`~`NFR-05`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 7대 핵심 기술 통제 감사(`FR-01`~`FR-07`: 리소스 위치, RAG IAM Deny, 서울 CMEK, Vertex AI 엔드포인트 격리, Audit Logs 싱크, 사외 도메인 차단, Access Approval), 4대 표준 라벨링(`FR-08`) 및 비기능 규약(`NFR-01`~`NFR-05`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 4개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP 호출 없이 7대 통제 매트릭스와 `gcloud` 복구 명령어가 담긴 `report.md` 생성을 확인한다.
  - **실환경 비파괴 감사 검증**: 읽기 전용 IAM 권한으로 7대 통제 영역을 실측하고, 일부 API 비활성화 시에도 Fail-Safe 폴백 동작을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01** (`gcp.resourceLocations` 서울 리전 강제) | **TC-01** | `diagnose.py` (`check_resource_locations`) |
| **FR-02** (RAG 벡터 인덱스 생성 IAM Deny) | **TC-02** | `diagnose.py` (`check_iam_deny_policies`) |
| **FR-03** (Cloud KMS CMEK 이중 암호화 감사) | **TC-03** | `diagnose.py` (`check_cmek_keys`) |
| **FR-04** (Vertex AI 서울 리전 엔드포인트 격리) | **TC-04** | `diagnose.py` (`check_vertex_endpoint`) |
| **FR-05** (Cloud Audit Logs 데이터 접근 감사 로깅) | **TC-05** | `diagnose.py` (`check_audit_logs`) |
| **FR-06** (사외 도메인 차단 조직 정책 감사) | **TC-06** | `diagnose.py` (`check_allowed_domains`) |
| **FR-07** (Access Approval 및 Transparency 감사) | **TC-07** | `diagnose.py` (`check_access_approval`) |
| **FR-08** (사내 거버넌스 4대 필수 라벨링 적용) | **TC-08** | `diagnose.py`, `README.md` |
| **NFR-01** (비파괴성 및 안전성 확보) | **TC-NFR-01** | `diagnose.py` (`run_gcloud_json`) |
| **NFR-02** (모의 실행 `--dry-run`) | **TC-NFR-02** | `diagnose.py`, `report.md` |
| **NFR-03** (실행 성능) | **TC-NFR-03** | `diagnose.py` |
| **NFR-04** (민감 정보 비식별화) | **TC-NFR-04** | `diagnose.py`, `report.md` |
| **NFR-05** (리포트 절대 경로 저장 보장) | **TC-NFR-05** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: 물리적 국내 위치(`gcp.resourceLocations`) 조직 정책 감사 검증
- **검증 대상**: `FR-01`
- **사전 조건**: `roles/orgpolicy.policyViewer` 보유 환경(또는 `--dry-run` 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -r asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: `constraints/gcp.resourceLocations`의 서울 리전(`asia-northeast3`) 강제 여부를 `PASS`/`FAIL`로 정확히 판정하고 결격 시 복구 CLI를 출력한다.

### TC-02: RAG 벡터 유출 차단(`aiplatform.indexes.*`) IAM Deny 감사 검증
- **검증 대상**: `FR-02`
- **사전 조건**: `roles/iam.securityReviewer` 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -r asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: 프로젝트 IAM Deny 정책 활성화 여부를 점검하고 미설정 시 `FAIL`과 복구 가이드를 제시한다.

### TC-03: 서울 리전 Cloud KMS CMEK 이중 암호화 감사 검증
- **검증 대상**: `FR-03`
- **사전 조건**: `roles/cloudkms.viewer` 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py --dry-run -r asia-northeast3`
- **기대 결과 (Pass 기준)**: 지정된 서울 리전(`asia-northeast3`) 내 활성 Cloud KMS 키링 및 암호화 키 존재 여부에 따라 `PASS`/`FAIL`을 판정한다.

### TC-04: Vertex AI 서울 리전 추론 엔드포인트 격리 감사 검증
- **검증 대상**: `FR-04`
- **사전 조건**: `gcloud` CLI 설치 및 실행 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py --dry-run -r asia-northeast3`
- **기대 결과 (Pass 기준)**: `api_endpoint_overrides/aiplatform`의 `asia-northeast3-aiplatform.googleapis.com` 설정 여부에 따라 `PASS`/`WARN`을 판정한다.

### TC-05: Cloud Audit Logs 데이터 접근 감사 로깅 점검 검증
- **검증 대상**: `FR-05`
- **사전 조건**: `roles/logging.viewer` 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -r asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: Cloud Logging 외부 격리 싱크 및 `DATA_READ`/`DATA_WRITE` 감사 설정 상태를 `PASS`/`FAIL`로 판정한다.

### TC-06: 사외 및 외국 계정 배제(`iam.allowedPolicyMemberDomains`) 감사 검증
- **검증 대상**: `FR-06`
- **사전 조건**: `roles/orgpolicy.policyViewer` 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -r asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: 사내 승인된 Google Workspace 도메인 제한 조직 정책 적용 여부를 `PASS`/`FAIL`로 판정한다.

### TC-07: 클라우드 제공자 임의 접근 차단(`Access Approval`) 감사 검증
- **검증 대상**: `FR-07`
- **사전 조건**: `roles/accessapproval.viewer` 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -r asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: `enrolledServices` 등록 및 사전 승인 강제 상태를 `PASS`/`WARN`으로 판정한다.

### TC-08: 사내 거버넌스 4대 필수 라벨링 적용 검증
- **검증 대상**: `FR-08`
- **사전 조건**: 진단 실행 후 생성된 `report.md` 및 `README.md` 존재.
- **실행 명령**: `report.md`, `README.md`, `diagnose.py` 내 인프라 라벨링 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=korea-nct-compliance-checker`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

### TC-NFR-01: 비파괴성, 최소 IAM 권한 및 Fail-Safe 예외 격리 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 일부 API가 비활성화되거나 읽기 전용 권한만 보유한 테스트 환경.
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -r asia-northeast3`
- **기대 결과 (Pass 기준)**: 리소스를 생성, 수정, 삭제하지 않으며 개별 API 오류 발생 시 `run_gcloud_json` 폴백으로 나머지 통제 항목 점검을 완결한다.

### TC-NFR-02: 모의 실행(`--dry-run`) 및 CLI 계약 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: GCP 인증 및 외부 네트워크 호출이 없는 로컬 환경.
- **실행 명령**: `python diagnose.py --help` 및 `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 4개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `-r`/`--region`) 출력 및 7대 통제 모의 매트릭스가 즉시 생성된다.

### TC-NFR-03: 7대 통제 경량 실행 성능 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: Python 3.11+ 공용 가상 환경.
- **실행 명령**: `python diagnose.py --dry-run` 실행 시간 측정
- **기대 결과 (Pass 기준)**: 7대 통제 판정 및 `report.md` 생성이 지연 없이 1초 이내 종료 코드 0으로 완료된다.

### TC-NFR-04: 민감 정보 비식별화 및 Bare URL 보안 규약 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: `--dry-run` 실행 후 생성된 `report.md` 존재.
- **실행 명령**: `report.md` 및 `diagnose.py` 정적 패턴 검사
- **기대 결과 (Pass 기준)**: 특정 기업 기밀, 실제 사내 프로젝트 ID, 도메인 및 PII 잔존 0건이며 가명 `sample-project-id`와 Bare URL `( https://... )` 표준만 사용된다.

### TC-NFR-05: 리포트 절대 경로 저장 보장 검증
- **검증 대상**: `NFR-05`
- **사전 조건**: 스크립트 디렉터리 외부 작업 디렉터리(예: `/tmp`)에서 실행하는 환경.
- **실행 명령**: `cd /tmp && python <SAMPLE_DIR>/diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실행 `cwd`(`/tmp`)와 무관하게 `<SAMPLE_DIR>/report.md` 절대 경로에 감사 보고서가 정확히 저장된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 GCP API 호출 없이 모의 감사 데이터로 7대 통제를 가상 실행한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 진단 대상 GCP 프로젝트 ID (미지정 시 `gcloud` 기본 프로젝트 사용). |
| `-r`, `--region` | `str` | `TARGET_REGION` 또는 `asia-northeast3` | 데이터 보관 및 처리 대상 국내 리전 (기본값: `asia-northeast3`). |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 모의 감사 데이터로 7대 핵심 기술 통제 시뮬레이션
python diagnose.py --dry-run

# 2. 특정 프로젝트의 서울 리전 기준 NCT 컴플라이언스 실측 감사
python diagnose.py --project my-nct-project --region asia-northeast3

# 3. 대화형 마법사로 프로젝트 및 리전 설정 저장 후 기본 실행
python diagnose.py --config && python diagnose.py
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `gcloud` CLI 인증 상태 (`--dry-run` 시 불필요).
- **모의 데이터**: `--dry-run` 실행 시 결정론적 모의 감사 데이터와 가명 프로젝트 `sample-project-id`를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-08`, `TC-NFR-01`~`TC-NFR-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-01`~`TC-07`, `TC-NFR-01` 비파괴 7대 통제 감사 정상 동작 확인.

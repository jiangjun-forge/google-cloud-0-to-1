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
| **FR-01**, **FR-02** (VPC-SC 및 웹 검색 Grounding 격리) | **TC-02**, **TC-04** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-03**, **FR-04** (5년 Bucket Lock 및 서울 CMEK) | **TC-02**, **TC-04** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-05**, **FR-06**, **FR-07** (Audit Logs, Model Armor, SDP) | **TC-02**, **TC-04** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-08**, **FR-09** (SA 키 차단 및 TLS 1.2+ SSL 정책) | **TC-02**, **TC-03**, **TC-04** | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **FR-10** (4대 필수 표준 라벨링 적용) | **TC-05** | `diagnose.py`, `README.md` |
| **NFR-01**, **NFR-03** (비파괴성 및 경량 성능) | **TC-04** | `diagnose.py` (`run_gcloud_json`) |
| **NFR-02**, **NFR-04**, **NFR-05** (가상 실행, 비식별화, 절대 경로 저장) | **TC-01**, **TC-02**, **TC-03** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 인터페이스 및 도움말 계약
- **실행 명령 및 사전 조건**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 7개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `--audit-bucket`, `--fail-on-violation`, `--kms-key`, `-l`/`--location`)가 누락 없이 출력된다.

### TC-02: 가상 실행 9대 규제 진단 및 절대 경로 저장
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 종료 코드 0 반환, `sample-project-id` 기준 9대 규제 `[PASS]`/`[WARN]`/`[FAIL]` 표와 복구 CLI가 포함된 `report.md`를 생성한다.

### TC-03: CI/CD 위반 차단 게이트 종료 코드 검증
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run --fail-on-violation`
- **기대 결과 (Pass 기준)**: 모의 결과 내 `[FAIL]` 항목 감지에 따라 종료 코드 `1`을 반환한다.

### TC-04: 실환경 9대 금융 규제 비파괴 감사
- **실행 명령 및 사전 조건**: `python diagnose.py -p <ID> -l asia-northeast3 --audit-bucket <BUCKET>` (사전 조건: 읽기 전용 IAM 역할)
- **기대 결과 (Pass 기준)**: 리소스를 변조하지 않고 9대 항목을 실측 감사하며, 개별 API 권한 부족 시 중단 없이 폴백 판정을 완료한다.

### TC-05: 4대 표준 라벨링 준수 검증
- **실행 명령 및 사전 조건**: `report.md` 및 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=korea-regulatory-perimeter-guard`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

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
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 (`TC-03`은 기대 종료 코드 `1`).
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-04` 비파괴 9대 규제 감사 정상 동작 확인.

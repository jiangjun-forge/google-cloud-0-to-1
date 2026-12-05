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
| **FR-01**, **FR-06** (리소스 위치 및 사외 도메인 조직 정책) | **TC-02**, **TC-04** | `diagnose.py` (`check_resource_locations`, `check_allowed_domains`) |
| **FR-02** (RAG 벡터 유출 차단 IAM Deny) | **TC-02**, **TC-04** | `diagnose.py` (`check_iam_deny_policies`) |
| **FR-03**, **FR-04** (서울 CMEK 및 Vertex AI 엔드포인트 격리) | **TC-02**, **TC-03**, **TC-04** | `diagnose.py` (`check_cmek_keys`, `check_vertex_endpoint`) |
| **FR-05**, **FR-07** (감사 로그 싱크 및 Access Approval) | **TC-02**, **TC-04** | `diagnose.py` (`check_audit_logs`, `check_access_approval`) |
| **FR-08** (4대 필수 표준 라벨링 적용) | **TC-05** | `diagnose.py`, `README.md` |
| **NFR-01**, **NFR-03** (비파괴성, 최소 권한, 경량 성능) | **TC-04** | `diagnose.py` (`run_gcloud_json`) |
| **NFR-02**, **NFR-04**, **NFR-05** (가상 실행, 비식별화, 절대 경로 저장) | **TC-01**, **TC-02**, **TC-03** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 인터페이스 및 도움말 계약
- **실행 명령 및 사전 조건**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 4개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `-r`/`--region`)가 누락 없이 출력된다.

### TC-02: 가상 실행 7대 통제 매트릭스 및 절대 경로 저장
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 종료 코드 0 반환, `sample-project-id` 기준 7대 통제 `PASS`/`WARN`/`FAIL` 판정과 복구 CLI가 포함된 `report.md`를 생성한다.

### TC-03: 국내 리전 파라미터 오버라이드
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run -r asia-northeast3`
- **기대 결과 (Pass 기준)**: 지정된 서울 리전(`asia-northeast3`)이 출력과 `report.md`에 정확히 반영된다.

### TC-04: 실환경 7대 통제 비파괴 감사 및 Fail-Safe
- **실행 명령 및 사전 조건**: `python diagnose.py -p <ID> -r asia-northeast3` (사전 조건: 읽기 전용 IAM 역할)
- **기대 결과 (Pass 기준)**: 리소스를 변조하지 않고 7대 항목을 감사하며, 개별 API 권한 부족 시 중단 없이 폴백 판정을 완료한다.

### TC-05: 4대 표준 라벨링 준수 검증
- **실행 명령 및 사전 조건**: `report.md` 및 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=korea-nct-compliance-checker`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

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
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-04` 비파괴 7대 통제 감사 정상 동작 확인.

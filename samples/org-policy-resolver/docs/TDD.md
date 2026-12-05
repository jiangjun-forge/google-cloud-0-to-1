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

# 테스트 설계서 (TDD): GCP 조직 정책(Organization Policy) 위반 감사 역추적 및 복구 (org-policy-resolver)

본 문서는 `org-policy-resolver`의 기능 요구 사항(`FR-01`~`FR-06`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 계층형 환경 설정 및 조회 범위 확정(`FR-01`), 활동 감사 로그 Code 9 역추적 및 제약 조건 ID 추출(`FR-02`), 가상 실행 모드(`FR-03`), `disable-enforce` 복구 명령 및 콘솔 가이드(`FR-04`), `report.md` 절대 경로 저장(`FR-05`), 4대 표준 라벨링(`FR-06`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 5개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: Cloud Logging 호출 없이 모의 위반 3건과 프로젝트 단위 `disable-enforce` 처방 생성을 확인한다.
  - **실환경 감사 로그 읽기 전용 검증**: `roles/logging.viewer` 권한으로 `status.code=9` 활동 감사 로그를 조회한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **TC-01**, **TC-03** | `diagnose.py` |
| **FR-02** (활동 감사 로그 Code 9 역추적 및 제약 조건 추출) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-04** (콘솔 가이드 및 `disable-enforce` 복구 명령) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-05** (마크다운 리포트 `report.md` 자동 생성) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-06** (4대 필수 표준 라벨링 적용) | **TC-05** | `diagnose.py`, `README.md` |
| **NFR-01** (최소 IAM 권한 준수) | **TC-04** | `diagnose.py` |
| **NFR-02** (비대화형 환경 호환성) | **TC-02**, **TC-03** | `diagnose.py` |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-02** | `diagnose.py`, `report.md` |
| **NFR-04** (리포트 절대 경로 저장 보장) | **TC-02** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 인터페이스 및 도움말 계약
- **실행 명령 및 사전 조건**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 5개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `-d`/`--days`, `-l`/`--limit`)가 누락 없이 출력된다.

### TC-02: 가상 실행 위반 3건 역추적 및 절대 경로 저장
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 이내 종료 코드 0 반환, `sample-project-id` 기준 3건의 위반 제약 조건 ID와 `disable-enforce` 복구 명령이 포함된 `report.md`를 생성한다.

### TC-03: 조회 기간 및 최대 건수 오버라이드
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run -d 14 -l 10`
- **기대 결과 (Pass 기준)**: 지정된 최근 14일, 최대 10건 조회 파라미터가 출력과 `report.md`에 반영된다.

### TC-04: 실환경 활동 감사 로그 읽기 전용 역추적
- **실행 명령 및 사전 조건**: `python diagnose.py -p <ID> -d 7 -l 5` (사전 조건: `roles/logging.viewer`)
- **기대 결과 (Pass 기준)**: 조직 정책을 변경하지 않고 읽기 전용으로 `status.code=9` 위반 이벤트와 처방을 출력한다.

### TC-05: 4대 표준 라벨링 준수 검증
- **실행 명령 및 사전 조건**: `report.md` 및 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=org-policy-resolver`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 Cloud Logging 호출 없이 가상 조직 정책 위반 시뮬레이션을 실행한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 진단 대상 GCP 프로젝트 ID (미입력 시 활성 프로젝트 자동 감지). |
| `-d`, `--days` | `int` | `DAYS` 또는 `7` | 조회 대상 최근 기간 일수 (기본값: `7`). |
| `-l`, `--limit` | `int` | `LIMIT_COUNT` 또는 `5` | 조회 대상 실패 로그 최대 건수 (기본값: `5`). |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 조직 정책 위반 시나리오 3건 시뮬레이션
python diagnose.py --dry-run

# 2. 특정 프로젝트의 최근 14일간 조직 정책 위반 로그 최대 10건 역추적
python diagnose.py --project my-dev-project --days 14 --limit 10

# 3. 대화형 마법사로 프로젝트 및 조회 기간 설정 후 실행
python diagnose.py --config && python diagnose.py
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `gcloud` CLI 인증 상태 (`--dry-run` 시 불필요).
- **모의 데이터**: `--dry-run` 실행 시 3건의 모의 조직 정책 위반 로그와 가명 프로젝트 `sample-project-id`를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-04` 읽기 전용 조회 정상 동작 확인.

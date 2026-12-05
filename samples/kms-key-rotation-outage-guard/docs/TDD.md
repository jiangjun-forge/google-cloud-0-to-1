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

# 테스트 설계서 (TDD): Cloud KMS CMEK 키 순환 및 구버전 비활성화 장애 예방기 (`kms-key-rotation-outage-guard`)

본 문서는 `kms-key-rotation-outage-guard`의 기능 요구 사항(`FR-01`~`FR-05`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 계층형 KMS 키 및 버킷 자동 탐지(`FR-01`), KMS 키 버전 및 버킷 객체 버전 교차 진단(`FR-02`), 가상 실행 모드(`FR-03`), 3단계 복구/재암호화 명령 및 `report.md` 절대 경로 저장(`FR-04`), 4대 표준 라벨링(`FR-05`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 7개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 API 호출 없이 모의 키 버전(v1~v3)과 1,250개 객체 분포 위험 판정 및 `rewrite` 처방 생성을 확인한다.
  - **실환경 읽기 전용 감사 검증**: `roles/cloudkms.viewer`, `roles/storage.objectViewer` 권한으로 실제 키 버전과 버킷 객체 암호화 태그를 조회한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 KMS/버킷 자동 탐지) | **TC-01**, **TC-03** | `diagnose.py` |
| **FR-02** (KMS 버전 및 객체 암호화 분포 정밀 진단) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-04** (3단계 복구/`rewrite` 명령 및 리포트 생성) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-05** (4대 필수 표준 라벨링 적용) | **TC-05** | `diagnose.py`, `README.md` |
| **NFR-01** (최소 IAM 권한 준수) | **TC-04** | `diagnose.py` |
| **NFR-02** (비대화형 환경 호환성) | **TC-02**, **TC-03** | `diagnose.py` |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-02** | `diagnose.py`, `report.md` |
| **NFR-04** (리포트 절대 경로 저장 보장) | **TC-02** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 인터페이스 및 도움말 계약
- **실행 명령 및 사전 조건**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 7개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `-b`/`--bucket`, `-n`/`--key-name`, `-k`/`--keyring`, `-l`/`--location`)가 누락 없이 출력된다.

### TC-02: 가상 실행 버전 종속성 진단 및 절대 경로 저장
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 이내 종료 코드 0 반환, v1~v3 라이프사이클 표와 `restore` -> `rewrite` -> `disable` 3단계 복구 명령이 포함된 `report.md`를 스크립트 디렉터리 절대 경로에 생성한다.

### TC-03: 키 링, 키 이름 및 버킷 오버라이드
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run -k prod-keyring -n customer-data-key -b sample-archive-bucket`
- **기대 결과 (Pass 기준)**: 지정된 키 링, 키 이름, 버킷명이 출력과 `report.md`에 정확히 반영된다.

### TC-04: 실환경 KMS/GCS 읽기 전용 교차 점검
- **실행 명령 및 사전 조건**: `python diagnose.py -p <ID> -l asia-northeast3 -k <KEYRING> -n <KEY>` (사전 조건: `cloudkms.viewer`, `storage.objectViewer`)
- **기대 결과 (Pass 기준)**: 키 상태나 객체를 변조하지 않고 읽기 전용으로 암호화 버전 분포와 위험 등급을 출력한다.

### TC-05: 4대 표준 라벨링 준수 검증
- **실행 명령 및 사전 조건**: `report.md` 및 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=kms-key-rotation-outage-guard`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

실행 진입점: `python diagnose.py [OPTIONS]`

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (flag) | `False` | 실제 GCP API 호출 없이 모의 CMEK 키 및 버킷 데이터로 가상 실행한다 |
| `--config` | `bool` (flag) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `""` (`PROJECT_ID`) | GCP 프로젝트 ID (미지정 시 `gcloud` 기본 프로젝트 사용) |
| `-b`, `--bucket` | `str` | `""` (`GCS_BUCKET_NAME`) | 점검 대상 Cloud Storage 버킷 이름 (미지정 시 KMS 연동 버킷 자동 탐색) |
| `-n`, `--key-name` | `str` | `customer-data-key` (`KMS_KEY_NAME`) | Cloud KMS 암호화 키 이름 |
| `-k`, `--keyring` | `str` | `prod-keyring` (`KMS_KEY_RING`) | Cloud KMS 키 링 이름 |
| `-l`, `--location` | `str` | `asia-northeast3` (`KMS_LOCATION`) | Cloud KMS 리전 위치 |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 시뮬레이션 실행 (모의 KMS 버전 및 버킷 객체 종속성 점검)
python diagnose.py --dry-run

# 2. 특정 KMS 키 링, 키 이름 및 리전 지정 실시간 진단
python diagnose.py --project sample-project-id --location asia-northeast3 --keyring prod-keyring --key-name customer-data-key

# 3. 단축 플래그로 특정 Cloud Storage 버킷까지 핀포인트 지정 점검
python diagnose.py -p sample-project-id -k prod-keyring -n customer-data-key -b sample-archive-bucket

# 4. 대화형 환경 설정 저장 후 기본 실행
python diagnose.py --config && python diagnose.py
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **모의 데이터**: `--dry-run` 실행 시 모의 키 버전(v1~v3)과 1,250개 객체 분포 및 가명 프로젝트 `sample-project-id`를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-04` 읽기 전용 교차 점검 정상 동작 확인.

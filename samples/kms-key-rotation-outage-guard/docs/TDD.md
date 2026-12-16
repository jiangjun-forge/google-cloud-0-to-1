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

본 문서는 `kms-key-rotation-outage-guard`의 기능 요구 사항(`FR-01`~`FR-05`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 계층형 KMS 키 및 버킷 자동 탐지(`FR-01`), KMS 키 버전 및 버킷 객체 버전 교차 진단(`FR-02`), 가상 실행 모드(`FR-03`), 3단계 복구/재암호화 명령 및 `report.md` 절대 경로 저장(`FR-04`), 4대 표준 라벨링(`FR-05`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 7개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 API 호출 없이 모의 키 버전(v1~v3)과 1,250개 객체 분포 위험 판정 및 `rewrite` 처방 생성을 확인한다.
  - **실환경 읽기 전용 감사 검증**: `roles/cloudkms.viewer`, `roles/storage.objectViewer` 권한으로 실제 키 버전과 버킷 객체 암호화 태그를 조회한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **TC-01** | `diagnose.py` |
| **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | **TC-02** | `diagnose.py`, `report.md` |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-03** | `diagnose.py`, `report.md` |
| **FR-04** (직관적 콘솔 조치 가이드 및 리포트 자동 생성) | **TC-04** | `diagnose.py`, `report.md` |
| **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | **TC-05** | `diagnose.py`, `README.md` |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **NFR-01** (최소 IAM 권한 준수) | **TC-NFR-01** | `diagnose.py` |
| **NFR-02** (비대화형 환경 호환성) | **TC-NFR-02** | `diagnose.py` |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-NFR-03** | `diagnose.py`, `report.md` |
| **NFR-04** (리포트 절대 경로 저장 보장) | **TC-NFR-04** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: 계층형 환경 설정 및 KMS 키/버킷 자동 탐지 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **실행 명령**: `python diagnose.py --help` 및 `python diagnose.py --dry-run -k prod-keyring -n customer-data-key -b sample-archive-bucket`
- **기대 결과 (Pass 기준)**: 종료 코드 0을 반환하며 7개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `-b`/`--bucket`, `-n`/`--key-name`, `-k`/`--keyring`, `-l`/`--location`)가 출력되고, 지정한 키 링/키/버킷명이 `.env`/기본값보다 우선 반영된다.

### TC-02: Cloud KMS 키 버전 및 Cloud Storage 객체 분포 교차 진단 검증
- **검증 대상**: `FR-02`
- **사전 조건**: `roles/cloudkms.viewer`, `roles/storage.objectViewer` 권한을 보유한 프로젝트(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -l asia-northeast3 -k <KEYRING> -n <KEY>` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: 키 버전 상태(`ENABLED`/`DISABLED`/`DESTROY_SCHEDULED`)와 버킷 객체 암호화 키 버전 분포를 교차 대조하여 `OK`/`WARNING`/`CRITICAL` 등급을 산출한다.

### TC-03: 가상 실행(`--dry-run`) 스모크 테스트 모드 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 및 외부 API 호출이 없는 로컬 실행 환경.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 이내 종료 코드 0을 반환하며, 모의 키 버전(v1~v3) 및 1,250개 객체 분포 기반 전체 진단 리포트를 출력한다.

### TC-04: 3단계 복구/`rewrite` 명령 및 표준 리포트(`report.md`) 자동 생성 검증
- **검증 대상**: `FR-04`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `gcloud kms keys versions restore`, `gcloud storage objects rewrite`, `gcloud kms keys versions disable` 3단계 복구 명령과 콘솔 URL(Bare URL)이 터미널 및 `report.md`에 자동 기록된다.

### TC-05: 사내 거버넌스 4대 필수 라벨링 적용 검증
- **검증 대상**: `FR-05`
- **사전 조건**: `TC-04` 실행 후 생성된 `report.md` 및 `README.md` 존재.
- **실행 명령**: `report.md`, `README.md`, `diagnose.py` 내 KMS/버킷 프로비저닝 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=kms-key-rotation-outage-guard`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

### TC-NFR-01: 최소 IAM 권한 준수 및 비파괴 점검 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: `roles/cloudkms.viewer`, `roles/storage.objectViewer` 읽기 권한만 보유한 테스트 계정.
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -l asia-northeast3 -k <KEYRING> -n <KEY>`
- **기대 결과 (Pass 기준)**: 키 상태나 객체를 변경하지 않고 읽기 전용 메타데이터 조회만으로 정상 완료된다.

### TC-NFR-02: 비대화형 CI/CD 환경 호환성 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 표준 입력이 리다이렉트된 비대화형 쉘 환경(`isatty() == False`).
- **실행 명령**: `python diagnose.py --dry-run < /dev/null`
- **기대 결과 (Pass 기준)**: 대화형 프롬프트 입력 대기(Hang) 없이 기본 후보를 자동 채택하고 종료 코드 0으로 종료된다.

### TC-NFR-03: 민감 정보 비식별화 및 Bare URL 보안 규약 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: `--dry-run` 실행 후 생성된 `report.md` 존재.
- **실행 명령**: `report.md` 및 `diagnose.py` 정적 패턴 검사
- **기대 결과 (Pass 기준)**: 실제 사내 프로젝트 ID, 실제 버킷명, PII 잔존 0건이며 가명 `sample-project-id`와 Bare URL 괄호 병기 표준만 사용된다.

### TC-NFR-04: 리포트 절대 경로 저장 보장 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: 스크립트 디렉터리 외부 작업 디렉터리(예: `/tmp`)에서 실행하는 환경.
- **실행 명령**: `cd /tmp && python <SAMPLE_DIR>/diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실행 `cwd`(`/tmp`)와 무관하게 `<SAMPLE_DIR>/report.md` 절대 경로에 리포트가 정확히 저장된다.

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
  - `TC-01`~`TC-05`, `TC-NFR-01`~`TC-NFR-04` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-02`, `TC-NFR-01` 읽기 전용 교차 점검 정상 동작 확인.

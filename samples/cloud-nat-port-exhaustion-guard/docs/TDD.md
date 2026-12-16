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

# 테스트 설계서 (TDD): Cloud NAT 포트 고갈 및 사일런트 패킷 드롭 진단기

본 문서는 `cloud-nat-port-exhaustion-guard`의 기능 요구 사항(`FR-01`~`FR-06`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-06`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-06`)은 `TC-01`~`TC-06`으로, 모든 비기능 요구 사항(`NFR-01`~`NFR-04`)은 `TC-NFR-01`~`TC-NFR-04`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 모의 NAT 텔레메트리로 `OUT_OF_RESOURCES` 드롭 검출, `CRITICAL`/`WARNING` 등급 판정, `gcloud` 및 Linux 커널 처방 출력과 `report.md` 생성을 각각 단언한다.
- **비대화형 환경 및 읽기 전용 안전성 검증**: 파이프 입력 환경에서의 무정지 실행, 최소 권한 조회 경계, 서울 리전 기본 배치 및 `sample-project-id` 가명화를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (계층형 환경 설정 탐색 및 Cloud Router/NAT 자동 확정) | **TC-01** | `--help` 7개 옵션 및 커스텀 `--router`/`--nat`/`-d` 파라미터 해석 검증 |
| **FR-02** (DPA 설정 및 Cloud Monitoring 포트/드롭 텔레메트리 진단) | **TC-02** | `OUT_OF_RESOURCES` 드롭 건수, 피크 포트 점유율 및 `CRITICAL` 판정 검증 |
| **FR-03** (`--dry-run` 외부 무호출 스모크 테스트 모드) | **TC-03** | 외부 GCP API 호출 없이 1초 이내 종료 코드 `0` 완주 검증 |
| **FR-04** (`minPortsPerVm` 상향 CLI 및 `tcp_syn_retries` 처방 생성) | **TC-04** | `--min-ports-per-vm=256` 명령어 및 Linux 커널 `tcp_syn_retries` 처방 출력 검증 |
| **FR-05** (`report.md` 자동 덮어쓰기 및 콘솔 Bare URL 출력) | **TC-05** | 스크립트 디렉터리 `report.md` 생성 및 Cloud NAT 콘솔 Bare URL 포함 검증 |
| **FR-06** (네트워크 리소스 가이드 내 4대 표준 라벨 주입) | **TC-06** | 출력 및 `report.md` 내 4대 표준 라벨 플래그 포함 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (읽기 전용 최소 IAM 권한 준수) | **TC-NFR-01** | 진단 실행 중 Cloud NAT 및 라우터 구성 미변경 검증 |
| **NFR-02** (비대화형 환경 무정지 호환성) | **TC-NFR-02** | 파이프 비대화형 입력(`echo ""`) 시 입력 대기 없이 종료 코드 `0` 반환 검증 |
| **NFR-03** (민감 정보 및 실환경 프로젝트 비식별화) | **TC-NFR-03** | `sample-project-id` 가명 유지 및 실환경 프로젝트 ID, PII 0건 검증 |
| **NFR-04** (서울 리전 기본 네트워크 점검 배치) | **TC-NFR-04** | `-r asia-northeast3` 기본 리전 적용 및 출력 반영 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 CLI 옵션 계약 및 라우터/NAT 파라미터 해석 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help` 및 `python diagnose.py --dry-run --router cr-prod-seoul --nat nat-gw-prod -d 14`
- **기대 결과 (Pass 기준)**: `--help`로 7개 옵션이 출력되며, 지정된 라우터명, NAT 이름, 조회 기간(`14`일)이 출력 헤더에 정상 반영된다.

### TC-02: Cloud NAT DPA 및 패킷 드롭 텔레메트리 위험도 판정 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 모의 `OUT_OF_RESOURCES` 드롭(1,420건)과 피크 포트 점유율(98.8%)을 기반으로 `CRITICAL` 등급이 정확히 산출된다.

### TC-03: 외부 무호출 가상 실행(`--dry-run`) 스모크 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 미구성 또는 오프라인 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 GCP API 호출 없이 1초 이내에 종료 코드 `0`으로 완료된다.

### TC-04: DPA 최소 포트 상향 CLI 및 커널 재시도 복구 처방 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `--enable-dynamic-port-allocation --min-ports-per-vm=256` gcloud 명령어와 Linux 커널 `net.ipv4.tcp_syn_retries=6` 설정 가이드가 출력된다.

### TC-05: 마크다운 리포트(`report.md`) 자동 생성 및 콘솔 URL 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 파일 확인
- **기대 결과 (Pass 기준)**: 스크립트 디렉터리 절대 경로에 `report.md`가 자동 생성(덮어쓰기)되며 Cloud NAT 콘솔 Bare URL이 포함된다.

### TC-06: 4대 표준 리소스 라벨링 주입 검증
- **검증 대상**: `FR-06`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=cloud-nat-port-exhaustion-guard`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 누락 없이 포함된다.

### TC-NFR-01: 읽기 전용 최소 IAM 권한 및 비파괴 실행 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 진단 수행 중 Cloud Router 또는 Cloud NAT 구성을 변경하는 쓰기 API가 일절 호출되지 않는다.

### TC-NFR-02: 비대화형 파이프 입력 무정지 실행 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `not sys.stdin.isatty()` 감지 시 대화형 선택기를 우회해 입력 대기(Hang) 없이 종료 코드 `0`을 반환한다.

### TC-NFR-03: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명이 일관되게 적용되며 실환경 프로젝트 ID 및 실명 PII가 0건임을 확인한다.

### TC-NFR-04: 서울 리전(`asia-northeast3`) 기본 배치 준수 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -r asia-northeast3`
- **기대 결과 (Pass 기준)**: 기본 점검 리전 `asia-northeast3`가 터미널 출력과 `report.md`에 정확히 반영된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 GCP API 호출 없이 모의 인프라 데이터로 가상 실행한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 점검 대상 GCP 프로젝트 ID를 지정한다. |
| `-d`, `--days` | `int` | `7` | Cloud Monitoring 메트릭 조회 기간을 일 단위로 지정한다. |
| `--nat` | `str` | `NAT_NAME` 또는 자동 감지 | 점검 대상 Cloud NAT 게이트웨이 이름을 지정한다. |
| `-r`, `--region` | `str` | `asia-northeast3` | 점검 대상 인프라 리전을 지정한다. |
| `--router` | `str` | `ROUTER_NAME` 또는 자동 감지 | 점검 대상 Cloud Router 이름을 지정한다. |

### 테스트 조합 호출 예시

```bash
# 1. 서울 리전의 특정 Cloud Router 및 Cloud NAT 게이트웨이를 14일 기준으로 정밀 진단
python diagnose.py -p my-prod-project -r asia-northeast3 --router cr-prod-seoul --nat nat-gw-prod -d 14

# 2. 프로젝트 활성 설정 기반으로 최근 30일 NAT 포트 사용 추이 자동 탐지
python diagnose.py -d 30
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 모의 `OUT_OF_RESOURCES` 드롭(1,420건) 및 피크 포트 98.8% 시뮬레이션 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-06** 및 **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

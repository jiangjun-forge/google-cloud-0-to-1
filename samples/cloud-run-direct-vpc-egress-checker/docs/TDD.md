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

# 테스트 설계서 (TDD): Cloud Run Direct VPC Egress 구성 및 네트워크 연결성 진단기

본 문서는 `cloud-run-direct-vpc-egress-checker`의 기능 요구 사항(`FR-01`~`FR-08`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-08`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-08`)은 `TC-01`~`TC-08`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-04`)은 `TC-NFR-01`~`TC-NFR-04`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 내장 4개 서비스 시나리오(`CONNECTOR`, 서브넷 IP 고갈, PGA 미활성화, Cloud NAT 누락, 정상 구성)의 판정과 Direct VPC 전환 명령어, `report.md` 생성을 각각 단언한다.
- **읽기 전용 보안 경계 및 비대화형 호환성 검증**: 비파괴 조회 원칙, `sample-project-id` 가명화, 서울 리전 기본 배치 및 파이프 환경 무정지 실행을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (계층형 환경 설정 탐색 및 점검 서비스 자동 확정) | **TC-01** | `--help` 5개 옵션 및 커스텀 `-r`/`-s` 파라미터 해석 검증 |
| **FR-02** (레거시 VPC Connector 대 Direct VPC Egress 분류) | **TC-02** | `CONNECTOR` 대 `DIRECT_VPC` 이그레스 유형 분류 정확도 검증 |
| **FR-03** (서브넷 CIDR 가용 IP 대비 `maxScale` 고갈 위험 평가) | **TC-03** | 소규모 서브넷 CIDR 대비 `maxScale` IP 고갈 위험 판정 검증 |
| **FR-04** (`privateIpGoogleAccess` 및 `all-traffic` NAT 매핑 점검) | **TC-04** | PGA 비활성화 및 Cloud NAT 미매핑 결함 검출 검증 |
| **FR-05** (`--dry-run` 외부 무호출 스모크 테스트 모드) | **TC-05** | 외부 GCP API 호출 없이 1초 이내 종료 코드 `0` 완주 검증 |
| **FR-06** (`--clear-vpc-connector`, PGA 및 NAT 복구 명령 생성) | **TC-06** | 3종 복구 CLI 명령어 정상 출력 검증 |
| **FR-07** (`report.md` 자동 덮어쓰기 및 콘솔 Bare URL 출력) | **TC-07** | 스크립트 디렉터리 `report.md` 생성 및 콘솔 Bare URL 포함 검증 |
| **FR-08** (서비스 전환 및 테스트 가이드 내 4대 표준 라벨 주입) | **TC-08** | 출력 및 `report.md` 내 4대 표준 라벨 플래그 포함 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (읽기 전용 최소 IAM 권한 준수) | **TC-NFR-01** | 진단 실행 중 Cloud Run 서비스 및 VPC 서브넷 미변경 검증 |
| **NFR-02** (비대화형 환경 무정지 호환성) | **TC-NFR-02** | 파이프 비대화형 입력(`echo ""`) 시 입력 대기 없이 종료 코드 `0` 반환 검증 |
| **NFR-03** (민감 정보 및 실환경 프로젝트 비식별화) | **TC-NFR-03** | `sample-project-id` 가명 유지 및 실환경 프로젝트 ID, PII 0건 검증 |
| **NFR-04** (서울 리전 기본 Cloud Run 점검 배치) | **TC-NFR-04** | `-r asia-northeast3` 기본 리전 적용 및 출력 반영 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 CLI 옵션 계약 및 단일 서비스 필터 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help` 및 `python diagnose.py --dry-run -r asia-northeast3 -s payment-gateway-prod`
- **기대 결과 (Pass 기준)**: `--help`로 5개 옵션이 출력되며, 지정된 단일 서비스(`payment-gateway-prod`) 집중 진단 필터가 정상 반영된다.

### TC-02: 레거시 VPC Connector 대 Direct VPC Egress 분류 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 4개 모의 서비스 중 레거시 `CONNECTOR` 사용 서비스와 `DIRECT_VPC` 적용 서비스가 정확히 구분되어 출력된다.

### TC-03: 서브넷 CIDR 가용 IP 대비 `maxScale` 고갈 위험 판정 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 서브넷 가용 IP 부족 시나리오에 대해 IP 고갈 위험(`CRITICAL`/`WARNING`)이 정확히 판정된다.

### TC-04: Private Google Access 및 Cloud NAT 라우팅 정합성 검출 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `privateIpGoogleAccess` 미활성화 및 `all-traffic` Cloud NAT 미매핑 시나리오가 결함으로 검출된다.

### TC-05: 외부 무호출 가상 실행(`--dry-run`) 스모크 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 미구성 또는 오프라인 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 GCP API 호출 없이 1초 이내에 종료 코드 `0`으로 완료된다.

### TC-06: Direct VPC 전환 및 네트워크 복구 CLI 명령어 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `--clear-vpc-connector`, `--enable-private-ip-google-access` 및 Cloud NAT 생성 복구 명령어가 빠짐없이 출력된다.

### TC-07: 마크다운 리포트(`report.md`) 자동 생성 및 콘솔 URL 검증
- **검증 대상**: `FR-07`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 파일 확인
- **기대 결과 (Pass 기준)**: 스크립트 디렉터리 절대 경로에 `report.md`가 자동 생성(덮어쓰기)되며 Cloud Run/VPC 콘솔 Bare URL이 포함된다.

### TC-08: 4대 표준 리소스 라벨링 주입 검증
- **검증 대상**: `FR-08`
- **사전 조건**: **TC-07** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=cloud-run-direct-vpc-egress-checker`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 누락 없이 포함된다.

### TC-NFR-01: 읽기 전용 최소 IAM 권한 및 비파괴 실행 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 진단 수행 중 Cloud Run 서비스 설정이나 VPC 서브넷을 수정하는 쓰기 API가 일절 호출되지 않는다.

### TC-NFR-02: 비대화형 파이프 입력 무정지 실행 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `not sys.stdin.isatty()` 감지 시 대화형 선택기를 우회해 입력 대기(Hang) 없이 종료 코드 `0`을 반환한다.

### TC-NFR-03: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-07** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명이 유지되며 실환경 프로젝트 ID 및 실명 PII가 0건임을 확인한다.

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
| `-r`, `--region` | `str` | `asia-northeast3` | Cloud Run 배포 및 점검 리전을 지정한다. |
| `-s`, `--service` | `str` | `SERVICE_NAME` 또는 전체 서비스 | 점검 대상 Cloud Run 서비스 이름을 지정한다 (미지정 시 리전 내 전수 점검). |

### 테스트 조합 호출 예시

```bash
# 1. 서울 리전 내 모든 Cloud Run 서비스의 VPC 이그레스 및 서브넷 IP 전수 점검
python diagnose.py -p my-prod-project -r asia-northeast3

# 2. 특정 단일 Cloud Run 서비스의 Direct VPC Egress, PGA, Cloud NAT 집중 진단
python diagnose.py -p my-prod-project -r asia-northeast3 -s payment-gateway-prod
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 모의 4개 Cloud Run 서비스 시나리오를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-08** 및 **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

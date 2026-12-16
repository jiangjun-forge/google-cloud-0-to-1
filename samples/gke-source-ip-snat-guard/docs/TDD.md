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

# 테스트 설계서 (TDD): GKE 소스 IP(Client IP) 보존 및 SNAT/부하 불균형 진단기 (`gke-source-ip-snat-guard`)

본 문서는 `gke-source-ip-snat-guard`의 기능 요구 사항(`FR-01`~`FR-05`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 계층형 클러스터 및 리소스 자동 탐지(`FR-01`), `externalTrafficPolicy`/Weighted LB/파드 분포 정밀 진단(`FR-02`), 가상 실행 모드(`FR-03`), `kubectl patch`/YAML 및 `report.md` 절대 경로 저장(`FR-04`), 4대 표준 라벨링(`FR-05`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 7개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: 클러스터 접속 없이 3개 모의 서비스 시나리오(`CRITICAL`/`WARNING`/`HEALTHY`) 판정과 `--json` 출력을 확인한다.
  - **실환경 클러스터 읽기 전용 검증**: `roles/container.viewer` 권한으로 LoadBalancer Service와 Pod 분산 상태를 조회한다.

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

### TC-01: 계층형 환경 설정 및 GKE 대상 자동 탐지 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **실행 명령**: `python diagnose.py --help` 및 `python diagnose.py --dry-run --namespace ingress-gateway --json`
- **기대 결과 (Pass 기준)**: 종료 코드 0을 반환하며 7개 CLI 플래그(`--dry-run`, `--config`, `--project`, `--cluster`, `--json`, `--location`, `--namespace`)가 출력되고, 지정한 네임스페이스 및 JSON 출력 옵션이 우선 적용된다.

### TC-02: `externalTrafficPolicy`, Weighted LB 및 파드 분포 정밀 진단 검증
- **검증 대상**: `FR-02`
- **사전 조건**: `roles/container.viewer` 권한을 보유한 프로젝트(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py --project <PROJECT_ID> --cluster <CLUSTER> --location asia-northeast3` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: LoadBalancer Service의 `externalTrafficPolicy`, Weighted LB 애노테이션, 노드당 파드 분포 편차를 점검하여 `CRITICAL`/`WARNING`/`HEALTHY` 등급을 산출한다.

### TC-03: 가상 실행(`--dry-run`) 스모크 테스트 모드 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GKE 클러스터 접속이 없는 로컬 실행 환경.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 이내 종료 코드 0을 반환하며, 내장 3종 모의 서비스 시나리오 기반 진단 결과를 출력한다.

### TC-04: `kubectl patch`/Weighted LB YAML 처방 및 리포트(`report.md`) 자동 생성 검증
- **검증 대상**: `FR-04`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `kubectl patch` 명령어, Weighted LB 서비스 YAML, `topologySpreadConstraints` 템플릿과 공식 문서 Bare URL이 터미널 및 `report.md`에 자동 기록된다.

### TC-05: 사내 거버넌스 4대 필수 라벨링 적용 검증
- **검증 대상**: `FR-05`
- **사전 조건**: `TC-04` 실행 후 생성된 `report.md` 및 `README.md` 존재.
- **실행 명령**: `report.md`, `README.md`, `diagnose.py` 내 클러스터/서비스 배포 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gke-source-ip-snat-guard`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

### TC-NFR-01: 최소 IAM 권한 준수 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: `roles/container.viewer` 읽기 권한만 보유한 테스트 계정.
- **실행 명령**: `python diagnose.py --project <PROJECT_ID> --cluster <CLUSTER> --location asia-northeast3`
- **기대 결과 (Pass 기준)**: Service 또는 Pod 리소스를 변경하지 않고 읽기 전용 메타데이터 조회만으로 정상 완료된다.

### TC-NFR-02: 비대화형 CI/CD 환경 호환성 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 표준 입력이 리다이렉트된 비대화형 쉘 환경(`isatty() == False`).
- **실행 명령**: `python diagnose.py --dry-run < /dev/null`
- **기대 결과 (Pass 기준)**: 대화형 프롬프트 입력 대기(Hang) 없이 기본 후보를 자동 채택하고 종료 코드 0으로 종료된다.

### TC-NFR-03: 민감 정보 비식별화 및 Bare URL 보안 규약 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: `--dry-run` 실행 후 생성된 `report.md` 존재.
- **실행 명령**: `report.md` 및 `diagnose.py` 정적 패턴 검사
- **기대 결과 (Pass 기준)**: 실제 사내 프로젝트 ID, 클러스터 IP, PII 잔존 0건이며 가명 `sample-project-id`와 Bare URL 괄호 병기 표준만 사용된다.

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
| `--dry-run` | `bool` (flag) | `False` | 실제 Kubernetes 클러스터 호출 없이 가상 샘플 데이터로 진단한다 |
| `--config` | `bool` (flag) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project` | `str` | `PROJECT_ID` 또는 자동 감지 | 대상 GCP 프로젝트 ID |
| `--cluster` | `str` | `prod-core-cluster` (`CLUSTER_NAME`) | 대상 GKE 클러스터명 |
| `--json` | `bool` (flag) | `False` | 진단 결과를 JSON 포맷으로 표준 출력한다 |
| `--location` | `str` | `asia-northeast3` (`LOCATION`) | 대상 GKE 리전 또는 존 |
| `--namespace` | `str` | `None` (`NAMESPACE`) | 특정 Kubernetes 네임스페이스 필터 (미지정 시 전체 점검) |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 시뮬레이션 실행 (클러스터 접속 없이 SNAT 및 핫스팟 진단 표 확인)
python diagnose.py --dry-run

# 2. 특정 GKE 클러스터 및 리전 지정 실시간 진단
python diagnose.py --project sample-project-id --cluster prod-core-cluster --location asia-northeast3

# 3. 특정 네임스페이스 한정 점검 및 JSON 출력 (CI/CD 자동화 연계)
python diagnose.py --project sample-project-id --cluster prod-core-cluster --namespace ingress-gateway --json

# 4. 대화형 환경 설정 저장 후 기본 실행
python diagnose.py --config && python diagnose.py
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **모의 데이터**: `--dry-run` 실행 시 3개 모의 서비스 시나리오와 가명 프로젝트 `sample-project-id`를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-05`, `TC-NFR-01`~`TC-NFR-04` 전 항목 100% 통과 및 종료 코드 0 반환.
  - `--json` 출력 파싱 오류 0건, `report.md` 내 실제 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-02`, `TC-NFR-01` 읽기 전용 진단 정상 동작 확인.

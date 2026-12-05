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

# 테스트 설계서 (TDD): GKE Ingress 및 Gateway 502 Bad Gateway 원인 체인 역추적기 (`gke-ingress-502-resolver`)

본 문서는 `gke-ingress-502-resolver`의 기능 요구 사항(`FR-01`~`FR-05`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 계층형 클러스터 및 리소스 자동 탐지(`FR-01`), 4대 502 원인 체인 교차 진단(`FR-02`), 결정론적 가상 실행(`FR-03`), `BackendConfig` YAML/방화벽 명령 및 `report.md` 절대 경로 저장(`FR-04`), 4대 표준 라벨링(`FR-05`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 7개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: GCP 및 Kubernetes API 호출 없이 4대 결함 판정과 복구 YAML 생성을 확인한다.
  - **실환경 클러스터 통합 검증**: GKE 클러스터, 방화벽 규칙, Ingress/NEG 설정을 읽기 전용 권한으로 조회한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **TC-01**, **TC-03** | `diagnose.py` |
| **FR-02** (4대 502 원인 체인 정밀 진단) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-04** (복구 YAML/방화벽 CLI 및 리포트 생성) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-05** (4대 필수 표준 라벨링 적용) | **TC-05** | `diagnose.py`, `README.md` |
| **NFR-01** (최소 IAM 권한 준수) | **TC-04** | `diagnose.py` |
| **NFR-02** (비대화형 환경 호환성) | **TC-02**, **TC-03** | `diagnose.py` |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-02** | `diagnose.py`, `report.md` |
| **NFR-04** (리포트 절대 경로 저장 보장) | **TC-02** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 인터페이스 및 도움말 계약
- **실행 명령 및 사전 조건**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 7개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `-c`/`--cluster`, `-i`/`--ingress`, `-l`/`--location`, `-n`/`--namespace`)가 누락 없이 출력된다.

### TC-02: 가상 실행 4단계 체인 진단 및 절대 경로 저장
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 이내 종료 코드 0 반환, 4대 결함 코드(`FIREWALL_PROBE_BLOCKED`, `HEALTH_CHECK_PATH_MISMATCH`, `NEG_READINESS_GATE_MISSING`, `KEEPALIVE_TIMEOUT_INVERSION`) 및 `BackendConfig` 복구 YAML이 포함된 `report.md`를 생성한다.

### TC-03: 클러스터, 네임스페이스 및 Ingress 필터 오버라이드
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run -c prod-gke -n commerce -i web-ingress`
- **기대 결과 (Pass 기준)**: 지정된 클러스터, 네임스페이스, Ingress 필터가 출력과 `report.md`에 정확히 반영된다.

### TC-04: 실환경 GKE/방화벽 읽기 전용 교차 진단
- **실행 명령 및 사전 조건**: `python diagnose.py -p <ID> -l asia-northeast3 -c <CLUSTER>` (사전 조건: `container.viewer`, `compute.networkViewer`)
- **기대 결과 (Pass 기준)**: 클러스터, 방화벽, 백엔드 서비스 메타데이터를 읽기 전용으로 점검하고 등급을 출력한다.

### TC-05: 4대 표준 라벨링 준수 검증
- **실행 명령 및 사전 조건**: `report.md` 및 방화벽 CLI 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gke-ingress-502-resolver`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

실행 진입점: `python diagnose.py [OPTIONS]`

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (flag) | `False` | 실제 GCP 및 Kubernetes API 호출 없이 모의 데이터로 가상 실행한다 |
| `--config` | `bool` (flag) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `""` (`PROJECT_ID`) | GCP 프로젝트 ID (미지정 시 `gcloud` 기본 프로젝트 사용) |
| `-c`, `--cluster` | `str` | `""` (`CLUSTER_NAME`) | GKE 클러스터 이름 (미지정 시 자동 감지) |
| `-i`, `--ingress` | `str` | `""` (`INGRESS_NAME`) | 점검 대상 Ingress 또는 Gateway 리소스 이름 (미지정 시 전체 점검) |
| `-l`, `--location` | `str` | `asia-northeast3` (`LOCATION`) | GKE 클러스터 리전 또는 존 |
| `-n`, `--namespace` | `str` | `default` (`NAMESPACE`) | Kubernetes 네임스페이스 |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 시뮬레이션 실행 (GCP 및 Kubernetes API 호출 없이 4대 결함 점검)
python diagnose.py --dry-run

# 2. 특정 GKE 클러스터와 네임스페이스의 모든 Ingress 점검
python diagnose.py --project sample-project-id --location asia-northeast3 --cluster prod-gke --namespace commerce

# 3. 단축 플래그로 특정 Ingress 리소스 핀포인트 진단
python diagnose.py -p sample-project-id -c prod-gke -n commerce -i web-ingress

# 4. 대화형 환경 설정 저장 후 기본 실행
python diagnose.py --config && python diagnose.py
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **모의 데이터**: `--dry-run` 실행 시 내장 4대 결함 시뮬레이션 데이터와 가명 프로젝트 `sample-project-id`를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-04` 읽기 전용 교차 진단 정상 동작 확인.

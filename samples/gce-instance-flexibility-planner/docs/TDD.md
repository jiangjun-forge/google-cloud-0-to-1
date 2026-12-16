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

# 테스트 설계서 (TDD): Compute Engine 및 GKE 인스턴스 유연성 및 스톡아웃 방어 설계기

본 문서는 `gce-instance-flexibility-planner`의 기능 요구 사항(`FR-01`~`FR-08`) 및 비기능 요구 사항(`NFR-01`~`NFR-05`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-08`, `TC-NFR-01`~`TC-NFR-05`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-08`)은 `TC-01`~`TC-08`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-05`)은 `TC-NFR-01`~`TC-NFR-05`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 단일 머신 고착 취약점 스캔, 5단계 대체 머신 랭킹, GKE CCC YAML, MIG `instanceSelections`, Flex CUD 가이드, `report.md` 생성 및 `--json` 출력을 각각 단언한다.
- **비파괴 및 비식별화 검증**: 읽기 전용 조회 경계, 비대화형 파이프 실행 무정지, 서울 리전 기본 배치 및 `sample-project-id` 가명화를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (단일 머신 의존성 및 스톡아웃 취약점 스캔) | **TC-01** | 단일 머신 GKE 노드 풀 및 MIG 취약점 목록 식별 검증 |
| **FR-02** (`SHAPE_CATALOG` 기반 5단계 대체 머신 랭킹 산출) | **TC-02** | 커스텀 `--platform gke --base-machine n4-standard-16` 5단계 랭킹 검증 |
| **FR-03** (`activeMigration` 내장 `ComputeClass` YAML 생성) | **TC-03** | `autoscaling.gke.io/v1` 및 `activeMigration` 포함 CCC YAML 생성 검증 |
| **FR-04** (Regional MIG `instanceSelections` 및 `bulkInsert` 생성) | **TC-04** | MIG `instanceSelections` 정책 및 `bulkInsert` JSON 생성 검증 |
| **FR-05** (금액 기반 Compute Flexible CUD 최적화 가이드 출력) | **TC-05** | Flex CUD 포트폴리오 최적화 가이드 출력 검증 |
| **FR-06** (`report.md` 표준 마크다운 리포트 자동 덮어쓰기) | **TC-06** | 스크립트 디렉터리 절대 경로 `report.md` 자동 생성 및 갱신 검증 |
| **FR-07** (`--json` 구조화 JSON 표준 출력) | **TC-07** | `--json` 표준 출력 유효 JSON 파싱 및 핵심 필드 검증 |
| **FR-08** (GKE 노드 풀 및 MIG 가이드 내 4대 표준 라벨 주입) | **TC-08** | 출력 및 `report.md` 내 4대 표준 라벨 플래그 포함 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (읽기 전용 최소 IAM 권한 준수) | **TC-NFR-01** | 진단 실행 중 GKE 클러스터 및 MIG 리소스 미변경 검증 |
| **NFR-02** (순수 Python 단일 실행 및 비대화형 호환) | **TC-NFR-02** | `--help` 7개 옵션 출력 및 비대화형 파이프(`echo ""`) 무정지 종료 검증 |
| **NFR-03** (외부 호출 없는 결정론적 가상 실행) | **TC-NFR-03** | GCP 인증 없이 `--dry-run` 1초 이내 종료 코드 `0` 완주 검증 |
| **NFR-04** (민감 정보 및 실환경 프로젝트 비식별화) | **TC-NFR-04** | `sample-project-id` 가명 유지 및 실환경 프로젝트 ID, PII 0건 검증 |
| **NFR-05** (서울 리전 기본 인프라 배치 준수) | **TC-NFR-05** | 기본 배치 리전 `asia-northeast3` 반영 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 단일 머신 고착 취약점 스캔 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `instanceFlexibilityPolicy`가 결여된 모의 MIG와 단일 머신 GKE 노드 풀이 취약 리소스로 식별되어 출력된다.

### TC-02: 동등 사양 기반 5단계 대체 머신 랭킹 산출 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --platform gke --base-machine n4-standard-16 --region asia-northeast3`
- **기대 결과 (Pass 기준)**: GKE 전용 플랫폼 필터와 `n4-standard-16` 기준 5단계 대체 머신 랭킹이 정상 산출된다.

### TC-03: GKE Custom ComputeClass(`activeMigration`) YAML 생성 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` CCC 섹션 검사
- **기대 결과 (Pass 기준)**: `autoscaling.gke.io/v1` 스키마와 `activeMigration.optimizeRulePriority: true`가 포함된 `ComputeClass` YAML이 출력된다.

### TC-04: Compute Engine Regional MIG `instanceSelections` 및 `bulkInsert` 생성 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` MIG 섹션 검사
- **기대 결과 (Pass 기준)**: Regional MIG `instanceSelections` 정책 블록과 대규모 배치용 `bulkInsert` JSON 규격이 출력된다.

### TC-05: FinOps Flex CUD 포트폴리오 최적화 가이드 출력 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` FinOps 섹션 검사
- **기대 결과 (Pass 기준)**: 다중 머신 패밀리에 교차 적용되는 금액 기반 Compute Flexible CUD 최적화 가이드가 포함된다.

### TC-06: 마크다운 진단 리포트(`report.md`) 자동 생성 검증
- **검증 대상**: `FR-06`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 파일 확인
- **기대 결과 (Pass 기준)**: 스크립트 디렉터리 절대 경로에 취약점 표, 5단계 랭킹 및 매니페스트가 담긴 `report.md`가 자동 생성(덮어쓰기)된다.

### TC-07: `--json` 구조화 JSON 표준 출력 검증
- **검증 대상**: `FR-07`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 취약점 목록 및 대체 머신 랭킹 필드를 포함한다.

### TC-08: 4대 표준 리소스 라벨링 주입 검증
- **검증 대상**: `FR-08`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gce-instance-flexibility-planner`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 누락 없이 포함된다.

### TC-NFR-01: 읽기 전용 최소 IAM 권한 및 비파괴 실행 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실행 중 GKE 클러스터나 Compute Engine MIG 구성을 변경하는 쓰기 API가 일절 호출되지 않는다.

### TC-NFR-02: 순수 Python 단일 실행 및 비대화형 파이프 호환 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: Python 3 실행 환경, 비대화형 표준 입력
- **실행 명령**: `python diagnose.py --help` 및 `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `--help`로 7개 CLI 옵션이 출력되며, 비대화형 입력 시 입력 대기(Hang) 없이 종료 코드 `0`을 반환한다.

### TC-NFR-03: 외부 호출 없는 결정론적 가상 실행 성능 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: GCP 인증 미구성 또는 오프라인 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 GCP API 호출 없이 1초 이내에 종료 코드 `0`으로 완료된다.

### TC-NFR-04: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명이 유지되며 실환경 프로젝트 ID 및 실명 PII가 0건임을 확인한다.

### TC-NFR-05: 서울 리전(`asia-northeast3`) 기본 배치 준수 검증
- **검증 대상**: `NFR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --region asia-northeast3`
- **기대 결과 (Pass 기준)**: 기본 점검 및 매니페스트 배치 리전 `asia-northeast3`가 출력과 `report.md`에 정확히 반영된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 실제 GCP API 호출 없이 시뮬레이션 데이터로 유연성 설계 리포트 및 매니페스트를 생성한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `--project-id` | `str` | `""` (환경 변수 또는 활성 프로젝트) | 진단 대상 GCP 프로젝트 ID(미지정 시 활성 프로젝트 자동 감지). |
| `--base-machine` | `str` | 환경 변수 `BASE_MACHINE_TYPE` | 기준 머신 타입(예: `n2-standard-8`, `n2-standard-4`, `n4-standard-16`). |
| `--json` | flag (`bool`) | `False` | 진단 결과를 JSON 형식으로 표준 출력한다. |
| `--platform` | `str` (`all`, `gke`, `gce`) | `all` | 유연성 설계 대상 플랫폼. |
| `--region` | `str` | `asia-northeast3` | 진단 및 배치 대상 리전. |

### 테스트 조합 호출 예시

```bash
# 1. 서울 리전 GKE 대상 n2-standard-8 기준 유연성 설계
python diagnose.py --project-id my-prod-proj --region asia-northeast3 --platform gke --base-machine n2-standard-8

# 2. Compute Engine MIG 전용 JSON 출력
python diagnose.py --platform gce --base-machine n4-standard-16 --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 서울 리전(`asia-northeast3`), `n2-standard-8` 기준 모의 노드 풀 및 MIG 구성을 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-08** 및 **TC-NFR-01**~**TC-NFR-05** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

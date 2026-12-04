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

# 기술 상세 설계서 (TDD): Compute Engine 및 GKE 인스턴스 유연성 및 스톡아웃 방어 설계기

본 문서는 `gce-instance-flexibility-planner` 도구의 CLI 인터페이스, 환경 변수 폴백 규격, 기능 요구 사항(FR-01~) 및 산출물 검증 기준을 정의한다. 비즈니스 배경은 [BRD](BRD.md)에서, 4계층 시스템 토폴로지와 시퀀스 다이어그램 및 비기능 거버넌스(NFR-01~)는 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (단일 머신 고착 취약점 진단) | **NFR-01** (최소 IAM 권한 준수) | **FR-01** (단일 머신 의존성 및 스톡아웃 취약점 스캔) | `diagnose.py` (`scan_vulnerabilities`, `diagnose_workloads`) |
| **BR-02** (동등 사양 머신 랭킹 산출) | **NFR-02** (순수 Python 단일 실행) | **FR-02** (동등 사양 프로필 탐색 및 랭킹 엔진) | `diagnose.py` (`get_machine_profile`, `SHAPE_CATALOG`) |
| **BR-03** (GKE Custom ComputeClass 자동 생성) | **NFR-04** (자원 거버넌스 준수) | **FR-03** (GKE Custom ComputeClass 매니페스트 생성) | `diagnose.py` (`generate_gke_compute_class_manifest`) |
| **BR-04** (MIG instanceSelections 정책 생성) | **NFR-04** (자원 거버넌스 준수) | **FR-04** (Compute Engine Regional MIG 정책 생성) | `diagnose.py` (`generate_mig_policy_config`) |
| **BR-05** (FinOps Flex CUD 결합 가이드) | **NFR-03** (가상 실행 및 비식별화) | **FR-05** (진단 리포트 자동 생성 및 덮어쓰기) | `diagnose.py` (`generate_report_markdown`), `report.md` |
| **BR-06** (자원 거버넌스 라벨링 표준 준수) | **NFR-04** (자원 거버넌스 준수) | **FR-04, FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 실제 GCP API 호출 없이 시뮬레이션 데이터로 유연성 설계 리포트 및 매니페스트를 생성한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `--project-id` | `str` | `""` (환경 변수 또는 활성 프로젝트) | 진단 대상 GCP 프로젝트 ID(미지정 시 활성 프로젝트 자동 감지). |
| `--base-machine` | `str` | 환경 변수 `BASE_MACHINE_TYPE` | 기준 머신 타입(예: `n2-standard-8`, `n2-standard-4`, `n4-standard-16`). |
| `--json` | flag (`bool`) | `False` | 진단 결과를 JSON 형식으로 표준 출력한다. |
| `--platform` | `str` (`all`, `gke`, `gce`) | `all` | 유연성 설계 대상 플랫폼. |
| `--region` | `str` | `asia-northeast3` | 진단 및 배치 대상 리전. |

### 실전 호출 예시

```bash
# 1. 가상 실행 스모크 테스트
python diagnose.py --dry-run

# 2. 서울 리전 GKE 대상 n2-standard-8 기준 유연성 설계
python diagnose.py --project-id my-prod-proj --region asia-northeast3 --platform gke --base-machine n2-standard-8

# 3. Compute Engine MIG 전용 JSON 출력
python diagnose.py --platform gce --base-machine n4-standard-16 --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

설정값은 다음 5단계 우선순위로 확정된다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 GCP 프로젝트 ID | `--project-id` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `REGION` | 진단 및 배치 대상 리전 | `--region` > `.env` > `gcloud config get-value compute/region` > `asia-northeast3` |
| `TARGET_PLATFORM` | 유연성 설계 대상 플랫폼 (`all`, `gke`, `gce`) | `--platform` > `.env` > 기본값 `all` |
| `BASE_MACHINE_TYPE` | 동등 사양 랭킹 기준 머신 타입 | `--base-machine` > `.env` > 기본값 `n2-standard-8` |

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 단일 머신 의존성 및 스톡아웃 취약점 스캔
- `gcloud container node-pools list` 및 `gcloud compute instance-groups managed list` 명령을 통해 사내 클러스터와 MIG의 머신 구성을 점검한다.
- `instanceFlexibilityPolicy`가 결여된 단일 템플릿 MIG 및 단일 머신 노드 풀을 식별하여 잠재적 위험 목록을 생성한다.

### FR-02: 동등 사양 프로필 탐색 및 랭킹 엔진
- 입력받은 기준 머신 타입(예: `n2-standard-8`)의 코어 수와 메모리 비율을 추출하여 `SHAPE_CATALOG`와 매칭한다.
- N4(최신 세대), C4A(Axion ARM), N2D(AMD), N2(Intel), C3(Compute-Optimized) 등 동등 성능을 내는 복수 패밀리의 성능 지수와 상대 비용을 산출하여 5단계 우선순위 랭킹을 구성한다.

### FR-03: GKE Custom ComputeClass (CCC) 매니페스트 생성
- GKE 공식 `autoscaling.gke.io/v1` API 스키마에 따라 `ComputeClass` CRD YAML을 생성한다.
- 상위 우선순위 머신 자원이 복구되었을 때 워크로드를 자동으로 복귀시키는 `activeMigration.optimizeRulePriority: true` 및 `nodePoolAutoCreation.enabled: true` 속성을 내장한다.

### FR-04: Compute Engine Regional MIG 및 bulkInsert 정책 생성
- Compute Engine Regional MIG 배포 시 활용 가능한 `instanceSelections` 정책 블록 및 `gcloud compute instance-groups managed create` 명령어를 생성한다.
- 대규모 단기 배치/분석 작업을 위해 원자적 프로비저닝을 보장하는 `bulkInsert` API JSON 규격을 산출한다.

### FR-05: 마크다운 진단 리포트 (`report.md`) 자동 생성 및 덮어쓰기
- 진단 결과, 취약점 분석, 머신 랭킹 표, 플랫폼별 매니페스트 YAML 및 4대 표준 라벨이 적용된 정책 코드를 포함하는 표준 마크다운 리포트를 자동 덮어쓰기한다.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 실행 시 동일 디렉터리에 `report.md`를 자동 생성 및 덮어쓰기하며, 취약점 목록, 5단계 대체 머신 랭킹 표, GKE CCC YAML, Regional MIG JSON 정책을 포함한다.
- **스모크 테스트 검증**:
  - `python diagnose.py --help` 실행 시 종료 코드 0과 함께 전체 CLI 옵션이 출력되어야 한다.
  - `python diagnose.py --dry-run` 실행 시 외부 API 호출 없이 `sample-project-id` 가명으로 `report.md`가 정상 생성되어야 한다.

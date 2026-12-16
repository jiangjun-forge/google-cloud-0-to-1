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

# 테스트 설계서 (TDD): 서울 워크로드 대체 Compute Engine GPU 및 인프라 리전 레이턴시/가용성 프로브

본 문서는 `gce-region-latency-probe`의 기능 요구 사항(`FR-01`~`FR-07`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-07`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-07`)은 `TC-01`~`TC-07`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-04`)은 `TC-NFR-01`~`TC-NFR-04`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 네트워크 프로브 없이 APAC 4대 거점 리전과 비교군(`us-central1`)의 RTT 매트릭스, 100ms SLA 판정, GPU 지원 여부 필터링, `report.md` 생성 및 `--json` 출력을 각각 단언한다.
- **무권한 및 비대화형 호환성 검증**: 클라우드 자원 미생성, 비대화형 파이프 실행 무정지 및 가명 프로젝트(`sample-project-id`) 유지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (계층형 환경 설정 탐색 및 GPU/임계치 파라미터 확정) | **TC-01** | `--help` 6개 옵션 및 커스텀 `--gpu-type`/`--threshold-ms` 해석 검증 |
| **FR-02** (APAC 4대 리전 및 비교군 병렬 TCP RTT 계측) | **TC-02** | APAC 4개 리전 적합 판정 및 `us-central1` SLA 초과 배제 검증 |
| **FR-03** (GPU 가용성 카탈로그 필터링 및 최적 대체 리전 순위화) | **TC-03** | `--gpu-type H100 --threshold-ms 60.0` 교차 필터링 순위화 검증 |
| **FR-04** (`--dry-run` 외부 프로브 무호출 스모크 테스트 모드) | **TC-04** | 외부 네트워크 소켓 프로브 없이 1초 이내 종료 코드 `0` 완주 검증 |
| **FR-05** (대체 리전 배포 CLI, Teardown 안내 및 `report.md` 생성) | **TC-05** | 배포/정리 가이드 및 스크립트 디렉터리 `report.md` 자동 생성 검증 |
| **FR-06** (`--json` 구조화 JSON 표준 출력) | **TC-06** | `--json` 표준 출력 유효 JSON 파싱 및 리전별 RTT/GPU 필드 검증 |
| **FR-07** (대체 리전 배포 가이드 내 4대 표준 라벨 주입) | **TC-07** | 출력 및 `report.md` 내 4대 표준 라벨 플래그 포함 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (무권한 소켓 프로빙 및 최소 읽기 권한 준수) | **TC-NFR-01** | GCP 인증 없이 실행 및 클라우드 리소스 미생성 검증 |
| **NFR-02** (비대화형 환경 무정지 호환성) | **TC-NFR-02** | 파이프 비대화형 입력(`echo ""`) 시 입력 대기 없이 종료 코드 `0` 반환 검증 |
| **NFR-03** (민감 정보 및 실환경 프로젝트 비식별화) | **TC-NFR-03** | `sample-project-id` 가명 유지 및 실환경 프로젝트 ID, PII 0건 검증 |
| **NFR-04** (서울 리전 기준 100ms SLA 평가 기준 준수) | **TC-NFR-04** | 서울 기준 100ms 기본 임계치 적용 및 출력 반영 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 CLI 옵션 계약 및 파라미터 해석 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0`을 반환하며 6개 CLI 옵션(`--dry-run`, `--config`, `-p`/`--project`, `--gpu-type`, `--json`, `--threshold-ms`)과 기본값이 정상 출력된다.

### TC-02: APAC 4대 리전 및 비교군 RTT SLA 판정 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 도쿄, 오사카, 대만, 싱가포르 4개 리전이 100ms SLA 적합으로, `us-central1`이 SLA 초과로 정확히 판정된다.

### TC-03: 목표 GPU 기종 및 커스텀 RTT 임계치 교차 필터링 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --gpu-type H100 --threshold-ms 60.0`
- **기대 결과 (Pass 기준)**: `H100` 지원 리전 중 60ms 미만 조건을 충족하는 대체 리전만 우선순위대로 필터링되어 출력된다.

### TC-04: 외부 프로브 무호출 가상 실행(`--dry-run`) 스모크 검증
- **검증 대상**: `FR-04`
- **사전 조건**: 오프라인 또는 GCP 인증 미구성 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 TCP 소켓 프로빙 없이 1초 이내에 종료 코드 `0`으로 완료된다.

### TC-05: 대체 리전 배포/정리 가이드 및 `report.md` 자동 생성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 파일 확인
- **기대 결과 (Pass 기준)**: 최적 대체 리전 배포 CLI, Teardown 안내 및 RTT 매트릭스가 담긴 `report.md`가 자동 생성(덮어쓰기)된다.

### TC-06: `--json` 구조화 JSON 표준 출력 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 리전별 RTT, SLA 판정 및 지원 GPU 필드를 포함한다.

### TC-07: 4대 표준 리소스 라벨링 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gce-region-latency-probe`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 누락 없이 포함된다.

### TC-NFR-01: 무권한 소켓 프로빙 및 클라우드 자원 비파괴 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 별도 GCP 쓰기 권한 없이 실행되며 Compute Engine 인스턴스 생성 API를 일절 호출하지 않는다.

### TC-NFR-02: 비대화형 파이프 입력 무정지 실행 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `not sys.stdin.isatty()` 감지 시 대화형 선택기를 우회해 입력 대기(Hang) 없이 종료 코드 `0`을 반환한다.

### TC-NFR-03: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명이 유지되며 실환경 프로젝트 ID 및 실명 PII가 0건임을 확인한다.

### TC-NFR-04: 서울 리전(`asia-northeast3`) 기준 100ms SLA 기본값 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `--threshold-ms` 미지정 시 서울 리전 기준 기본 임계치 `100.0ms`가 적용되어 출력된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 실제 네트워크 프로브 없이 시뮬레이션 데이터로 진단한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `-p`, `--project` | `str` | `None` (환경 변수 또는 활성 프로젝트) | 대상 GCP 프로젝트 ID. |
| `--gpu-type` | `str` | `None` (전체 GPU) | 필터링할 GPU 모델명(예: `H100`, `A100`, `L4`, `G4`). |
| `--json` | flag (`bool`) | `False` | 진단 결과를 JSON 포맷으로 표준 출력한다. |
| `--threshold-ms` | `float` | `100.0` | 허용 최대 왕복 지연 시간(RTT) 임계치(ms 단위). |

### 테스트 조합 호출 예시

```bash
# 1. H100 GPU 지원 리전 중 60ms 이하 대안 탐색
python diagnose.py --gpu-type H100 --threshold-ms 60.0

# 2. CI/CD 연동용 JSON 출력
python diagnose.py --project my-prod-proj --gpu-type L4 --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), APAC 4개 리전 및 비교군(`us-central1`) 벤치마크 RTT 시뮬레이션 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-07** 및 **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

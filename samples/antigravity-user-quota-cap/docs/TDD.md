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

# 테스트 설계서 (TDD): Google Antigravity 사용자별 사용량 모니터링 및 쿼터 캡 진단기

본 문서는 `antigravity-user-quota-cap` 진단기의 기능 요구 사항(`FR-01`~`FR-08`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-08`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-08`)은 `TC-01`~`TC-08`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-04`)은 `TC-NFR-01`~`TC-NFR-04`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 내장 모의 인퍼런스 로그와 IAM 바인딩으로 집계, 초과자 판정, 통제성 분류, 처방 생성, SQL 출력, 리포트 생성 및 JSON 출력을 각각 단언한다.
- **보안 및 읽기 전용 안전성 검증**: 모의 실행 출력에 실환경 프로젝트 ID나 PII가 노출되지 않으며, 실제 프로젝트 IAM 정책을 변경하지 않음을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC`) | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (사용자별 인퍼런스 로그 수집 및 메트릭 파싱) | **TC-01** | 사용자별 프롬프트/응답 토큰, 요청 수 및 클라이언트 집계 검증 |
| **FR-02** (기간별 토큰 및 요청 수 캡 임계치 평가) | **TC-02** | 커스텀 기간(`--period`) 및 캡(`--cap-tokens`, `--cap-requests`) 초과자 식별 검증 |
| **FR-03** (IAM 바인딩 통제성 분류 및 커버리지 산출) | **TC-03** | `ENFORCEABLE_ALLOWED` 대 `NOT_ENFORCEABLE` 분류 및 커버리지 산출 검증 |
| **FR-04** (`CustomAntigravityCapBlocked` 조건부 만료 처방) | **TC-04** | 익일 자정(`00:00 UTC`) 자동 만료 조건식 IAM 차단 명령어 출력 검증 |
| **FR-05** (BigQuery Log Analytics SQL 및 배치 가이드) | **TC-05** | Log Analytics 표준 집계 SQL 및 정기 배치 연계 가이드 출력 검증 |
| **FR-06** (`report.md` 표준 마크다운 리포트 덮어쓰기) | **TC-06** | 스크립트 디렉터리 절대 경로 `report.md` 자동 생성 및 갱신 검증 |
| **FR-07** (`--json` 구조화 JSON 표준 출력) | **TC-07** | `--json` 표준 출력 유효 JSON 파싱 및 핵심 필드 포함 검증 |
| **FR-08** (배치 리소스 4대 표준 라벨 주입) | **TC-08** | 배치 가이드 명령어 내 4대 표준 라벨 플래그 포함 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC`) | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (읽기 전용 최소 IAM 권한 준수) | **TC-NFR-01** | 진단 실행 중 IAM 정책 변경 API 미호출 및 읽기 전용 동작 검증 |
| **NFR-02** (순수 Python 크로스 플랫폼 실행) | **TC-NFR-02** | `python diagnose.py --help` 단일 명령 정상 실행 및 7개 옵션 출력 검증 |
| **NFR-03** (외부 호출 없는 결정론적 가상 실행) | **TC-NFR-03** | 인증 미구성 환경에서 `--dry-run` 1초 이내 종료 코드 `0` 완주 검증 |
| **NFR-04** (민감 정보 및 실환경 프로젝트 비식별화) | **TC-NFR-04** | 출력 및 `report.md` 내 `sample-project-id` 가명 적용 및 실명 PII 0건 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 사용자별 인퍼런스 로그 메트릭 집계 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 모의 인퍼런스 로그에서 개발자 계정별 입력/출력 총 토큰, 요청 수 및 클라이언트 유형 표가 정상 집계되어 출력된다.

### TC-02: 기간별 커스텀 쿼터 캡 초과자 식별 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --period weekly --cap-tokens 10000000 --cap-requests 500`
- **기대 결과 (Pass 기준)**: 지정 기간(`weekly`) 및 커스텀 캡(`10,000,000` 토큰, `500` 요청) 기준으로 초과 사용자 목록이 재계산되어 출력된다.

### TC-03: IAM 바인딩 통제성 분류 및 커버리지 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 직접 `user:` 바인딩 대상은 `ENFORCEABLE_ALLOWED`, 그룹/상속 권한 대상은 `NOT_ENFORCEABLE`로 정확히 분류되고 통제 가능 비율이 출력된다.

### TC-04: 조건부 만료 IAM 마커 역할 차단 처방 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `CustomAntigravityCapBlocked` 마커 역할과 익일 자정(`00:00 UTC`) 자동 만료 조건식(`request.time < timestamp(...)`)이 포함된 `gcloud` 명령어가 출력된다.

### TC-05: BigQuery Log Analytics SQL 및 정기 배치 가이드 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: BigQuery Linked Dataset 표준 집계 SQL 쿼리와 Cloud Scheduler/Cloud Run 잡 기반 정기 자동화 배치 연계 가이드가 출력된다.

### TC-06: 마크다운 진단 리포트(`report.md`) 자동 생성 검증
- **검증 대상**: `FR-06`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 파일 확인
- **기대 결과 (Pass 기준)**: 스크립트 디렉터리 절대 경로에 표준 마크다운 서식의 `report.md`가 자동 생성(덮어쓰기)된다.

### TC-07: `--json` 구조화 JSON 표준 출력 검증
- **검증 대상**: `FR-07`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 사용자별 토큰, 요청 수, 통제성 분류 및 초과 여부 필드를 포함한다.

### TC-08: 배치 리소스 4대 표준 라벨링 준수 검증
- **검증 대상**: `FR-08`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=antigravity-user-quota-cap`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 온전히 포함된다.

### TC-NFR-01: 읽기 전용 최소 IAM 권한 및 비파괴 실행 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 불필요 (실환경 시 읽기 전용 3종 역할)
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실행 과정 중 `setIamPolicy` 등 쓰기 API를 호출하지 않고 모든 차단 조치를 명령어 처방으로만 출력한다.

### TC-NFR-02: 순수 Python 단일 명령 실행 및 옵션 출력 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 쉘 래퍼 없이 종료 코드 `0`을 반환하며 7개 CLI 옵션(`--dry-run`, `--config`, `--project-id`, `--period`, `--cap-tokens`, `--cap-requests`, `--json`)이 정상 출력된다.

### TC-NFR-03: 외부 호출 없는 결정론적 가상 실행 성능 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: GCP 인증 미구성 또는 오프라인 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 네트워크 호출 없이 1초 이내에 종료 코드 `0`으로 전체 진단 파이프라인을 완료한다.

### TC-NFR-04: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명이 일관되게 적용되며 실환경 프로젝트 ID 및 실명 PII가 0건임을 확인한다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 Cloud Logging 호출 없이 가상 시뮬레이션 데이터로 진단 리포트를 생성한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `--project-id` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 진단 대상 GCP 프로젝트 ID를 지정한다. |
| `--cap-requests` | `int` | `1000` | 사용자당 요청 수 캡 임계치를 지정한다. |
| `--cap-tokens` | `int` | `5000000` | 사용자당 토큰 캡 임계치를 지정한다. |
| `--json` | `bool` (플래그) | `False` | 진단 결과를 JSON 형식으로 표준 출력한다. |
| `--period` | `str` (`daily`, `weekly`, `monthly`) | `daily` | 쿼터 집계 기간을 지정한다. |

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: `--dry-run` 모드 내장 시뮬레이션 인퍼런스 로그(`sample-project-id`, `ENFORCEABLE_ALLOWED` 및 `NOT_ENFORCEABLE` 혼재 표본)를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-08** 및 **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. 생성된 `report.md`에 실제 프로젝트 ID, 개인 식별 정보(PII), API 키가 잔존하지 않음.
  3. 실환경 검증 시(`python diagnose.py --project-id <PROJECT_ID>`) `roles/logging.viewer`, `roles/serviceusage.serviceUsageViewer`, `roles/resourcemanager.viewer` 최소 권한만으로 정상 완료됨.

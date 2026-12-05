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

본 문서는 `antigravity-user-quota-cap` 진단기의 기능 요구 사항(`FR-01`~`FR-04`) 및 비기능 요구 사항(`NFR-01`~`NFR-03`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 및 인자 검증**: `--help` 출력 및 `--period`, `--cap-tokens`, `--cap-requests`, `--json`, `--project-id` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 내장 모의 인퍼런스 로그와 IAM 바인딩으로 전체 집계, 통제성 분류(`ENFORCEABLE_ALLOWED` 대 `NOT_ENFORCEABLE`), 처방 생성 및 `report.md` 출력을 검증한다.
- **비식별화 및 읽기 전용 안전성 검증**: 모의 실행 결과에 사내 실환경 프로젝트 ID나 PII가 노출되지 않으며, 실제 프로젝트 IAM 정책을 변경하지 않음을 확인한다.
- **자동화 출력 및 경계값 검증**: `--json` 구조화 출력, 커스텀 캡 임계치(`--cap-tokens`, `--cap-requests`) 및 기간(`daily`, `weekly`, `monthly`) 필터링을 검증한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (사용자별 사용량 집계 및 메트릭 파싱) | **TC-02**, **TC-03** | `--dry-run` 및 커스텀 기간/캡 조합 실행 |
| **FR-02** (쿼터 캡 임계치 평가 및 통제성 분류) | **TC-02**, **TC-03** | 초과자 판정 및 `ENFORCEABLE_ALLOWED` / `NOT_ENFORCEABLE` 분류 확인 |
| **FR-03** (안전 처방전 및 조건부 만료 IAM 차단 명령어) | **TC-02**, **TC-04** | `CustomAntigravityCapBlocked` 조건식 명령어 및 Log Analytics SQL 출력 확인 |
| **FR-04** (마크다운 진단 리포트 자동 생성) | **TC-02**, **TC-05** | `report.md` 생성 및 JSON 출력 구조 확인 |
| **NFR-01** (최소 IAM 권한 준수) | **TC-06** | 읽기 전용 실행 및 IAM 변경 미수행 확인 |
| **NFR-02** (순수 Python 직접 실행) | **TC-01**, **TC-02** | `python diagnose.py` 단일 명령 종료 코드 `0` 확인 |
| **NFR-03** (가상 실행 및 비식별화) | **TC-02**, **TC-06** | `sample-project-id` 가명 적용 및 외부 네트워크 미호출 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 7개 CLI 옵션(`--dry-run`, `--config`, `--project-id`, `--period`, `--cap-tokens`, `--cap-requests`, `--json`) 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 리포트 생성
- **검증 대상**: `FR-01`~`FR-04`, `NFR-02`, `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 1초 내 종료 코드 `0` 반환, `sample-project-id` 기반 모의 집계, 초과자 분류, `CustomAntigravityCapBlocked` 처방 및 `report.md` 생성

### TC-03: 주간 기간 및 커스텀 쿼터 캡 옵션 검증
- **검증 대상**: `FR-01`, `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --period weekly --cap-tokens 10000000 --cap-requests 500`
- **기대 결과 (Pass 기준)**: 지정 기간(`weekly`) 및 커스텀 캡(`10,000,000` 토큰 / `500` 요청) 기준으로 초과자 재계산 및 리포트 반영

### TC-04: 조건부 만료 처방 및 BigQuery SQL 포함 검증
- **검증 대상**: `FR-03`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `report.md` 내 익일 자정(`00:00 UTC`) 자동 만료 조건식 gcloud 명령어와 BigQuery Log Analytics SQL 포함 확인

### TC-05: JSON 구조화 출력 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 사용자별 토큰, 요청 수, 초과 여부 키 포함

### TC-06: 비식별화 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`, `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 출력 및 리포트 감사
- **기대 결과 (Pass 기준)**: 실환경 프로젝트 ID 및 실명 PII 미포함, 실제 IAM 정책 변경 API 미호출 확인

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
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. 생성된 `report.md`에 실제 프로젝트 ID, 개인 식별 정보(PII), API 키가 잔존하지 않음.
  3. 실환경 검증 시(`python diagnose.py --project-id <PROJECT_ID>`) `roles/logging.viewer`, `roles/serviceusage.serviceUsageViewer`, `roles/resourcemanager.viewer` 최소 권한만으로 정상 완료됨.

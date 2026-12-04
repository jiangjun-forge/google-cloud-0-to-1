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

# 기술 상세 설계서 (TDD): Google Antigravity 사용자별 사용량 모니터링 및 쿼터 캡 진단기

본 문서는 `antigravity-user-quota-cap` 진단기의 CLI 옵션, 환경 변수 폴백 규격, 기능적 기술 요구 사항(`FR-01`~`FR-04`) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 토폴로지 및 시퀀스 다이어그램과 비기능 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (사용자별 토큰 사용량 투명성 확보) | **NFR-01** (최소 IAM 권한 준수) | **FR-01** (사용자별 사용량 집계 및 메트릭 파싱) | `diagnose.py` (`fetch_inference_logs`, `parse_usage_data`) |
| **BR-02** (쿼터 캡 초과자 식별 및 위험도 판정) | **NFR-02** (순수 Python 직접 실행) | **FR-02** (쿼터 캡 임계치 평가 및 통제성 분류) | `diagnose.py` (`evaluate_quota_caps`, `classify_iam_enforceability`) |
| **BR-03** (마커 역할 기반 안전 처방 제시) | **NFR-03** (가상 실행 모드 지원) | **FR-03** (안전 처방전 및 조건부 만료 IAM 차단 명령어 출력) | `diagnose.py` (`prescribe_iam_actions`), `report.md` |
| **BR-04** (엔터프라이즈 자동화 배치 연계 가이드) | **NFR-03** (민감 정보 비식별화) | **FR-04** (마크다운 진단 리포트 자동 생성 및 덮어쓰기) | `diagnose.py` (`generate_markdown_report`), `report.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 Cloud Logging 호출 없이 가상 시뮬레이션 데이터로 진단 리포트를 생성한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `--project-id` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 진단 대상 GCP 프로젝트 ID를 지정한다. |
| `--cap-requests` | `int` | `1000` | 사용자당 요청 수 캡 임계치를 지정한다. |
| `--cap-tokens` | `int` | `5000000` | 사용자당 토큰 캡 임계치를 지정한다. |
| `--json` | `bool` (플래그) | `False` | 진단 결과를 JSON 형식으로 표준 출력한다. |
| `--period` | `str` (`daily`, `weekly`, `monthly`) | `daily` | 쿼터 집계 기간을 지정한다. |

### 실전 호출 예시

```bash
# 1. 가상 시뮬레이션으로 전체 진단 및 report.md 생성 검증
python diagnose.py --dry-run

# 2. 특정 프로젝트의 주간(weekly) 사용량을 1,000만 토큰 캡 기준으로 진단
python diagnose.py --project-id my-prod-project --period weekly --cap-tokens 10000000

# 3. 일일 요청 수 상한 500회 기준 초과자 탐색 및 JSON 파이프라인 연동 출력
python diagnose.py --period daily --cap-requests 500 --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 GCP 프로젝트 ID | `gcloud config get-value project` 활성 프로젝트 자동 감지 (가상 실행 시 `sample-project-id`) |
| `CAP_PERIOD` | 쿼터 집계 기간 (`daily`, `weekly`, `monthly`) | 기본값 `daily` 적용 |
| `CAP_TOKENS` | 사용자당 토큰 상한 임계치 | 기본값 `5000000` 적용 |
| `CAP_REQUESTS` | 사용자당 요청 수 상한 임계치 | 기본값 `1000` 적용 |

모든 설정 값은 다음 5단계 계층형 우선순위에 따라 해석한다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 사용자별 사용량 집계 및 메트릭 파싱
- Cloud Logging의 `logName="projects/{PROJECT_ID}/logs/businessaicode.googleapis.com%2Finference_response"` 필터로 지정 기간(`--period`) 로그를 조회한다.
- 로그 페이로드(`jsonPayload`)에서 호출자 ID(`principalEmail`), 입력 토큰(`promptTokenCount`), 출력 토큰(`candidatesTokenCount`), 클라이언트 타입(`clientInfo`)을 추출하여 사용자별로 합산한다.

### FR-02: 쿼터 캡(Cap) 임계치 평가 및 통제성 분류
- 지정된 캡 기준(기본값: 일일 5,000,000 토큰 또는 1,000회 요청)을 초과한 사용자를 식별한다.
- 프로젝트 IAM 정책 바인딩을 분석하여 통제 가능 여부를 분류한다:
  - `ENFORCEABLE_ALLOWED`: 직접 `user:` 바인딩으로 기본 역할(`roles/discoveryengine.agentspaceUser`)을 보유하여 마커 역할로 차단 가능한 대상
  - `NOT_ENFORCEABLE`: Google 그룹(`group:`), 도메인(`domain:`), 상속 권한, 상위 관리자 역할 보유자로 직접 차단이 불가하여 수동 검토가 필요한 대상

### FR-03: 안전 처방전 및 조건부 만료 IAM 차단 명령어 출력
- 캡 초과 사용자에 대해 프로젝트 레벨에서 안전하게 권한을 임시 제한하는 gcloud 명령어(`CustomAntigravityCapBlocked` 부여)와 익일 자정(`00:00 UTC`) 자동 만료 조건식(`request.time < timestamp(...)`)을 적용한 무인 자율 복구 명령어를 처방한다.
- 대규모 개발 조직 전수 조사를 위한 Cloud Logging Log Analytics(BigQuery Linked Dataset) 표준 집계 SQL 쿼리를 제공한다.

### FR-04: 마크다운 진단 리포트(`report.md`) 자동 생성 및 덮어쓰기
- 진단 실행 시 터미널 요약 표, 초과 계정별 상세 분석, IAM 처방 명령어 및 Log Analytics SQL을 포함한 `report.md`를 자동 생성 및 덮어쓴다.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 전사 Antigravity 사용량 지표, 쿼터 캡 초과자 분류 표, 조건부 만료 IAM 명령어 및 BigQuery Log Analytics 집계 SQL을 포함한다.
- **검증 명령어**:
  - `python diagnose.py --help`: 7개 CLI 옵션 및 기본값 정상 출력 확인.
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 및 `sample-project-id` 기반 `report.md` 갱신 확인.

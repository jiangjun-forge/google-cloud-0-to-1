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

# 기술 상세 설계서 (TDD): Cloud Run Compute CUD 약정 할인 최적화 및 권장 엔진 과소 약정 분석

본 문서는 `cloud-run-cud-optimizer`의 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 규격, 기능적 기술 요구 사항(`FR-01`~`FR-05`) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 4계층 런타임 토폴로지, 시퀀스 다이어그램 및 비기능 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (현장 장애 및 리스크 사전 탐지) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (Cloud Run 사용량 및 사전 최적화 정밀 진단) | `diagnose.py` (`analyze_cloud_run_usage`, `check_pre_optimization`) |
| **BR-02** (표준화된 자동 진단 체계 구축) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_metrics`, `--dry-run`) |
| **BR-04** (실무자 조치 가이드 및 리포트 안내) | **NFR-03** (보안 규약 준수) | **FR-04** (콘솔 조치 가이드 및 CUD 구매 절차 안내) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (자원 거버넌스 라벨링 표준 준수) | **NFR-04** (자원 거버넌스 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 모의 데이터를 활용하여 실제 호출 없이 진단 로직을 사전 검증한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `--project-id` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 진단 대상 GCP 프로젝트 ID를 지정한다. |
| `--billing-account-id` | `str` | `BILLING_ACCOUNT_ID` 또는 `012345-6789AB-CDEF01` | 분석 대상 Cloud Billing 계정 ID를 지정한다. |
| `--json` | `bool` (플래그) | `False` | 진단 및 약정 산출 결과를 JSON 형식으로 표준 출력한다. |
| `--lookback-days` | `int` | `90` | 사용량 시계열 분석 기간을 일 단위로 지정한다. |
| `--safety-margin` | `float` | `0.85` | 최저 바닥선(Trough) 대비 안전 마진 계수(`0.5` ~ `0.95`)를 지정한다. |

### 실전 호출 예시

```bash
# 1. 가상 시계열 데이터로 과소 약정 갭 및 1년/3년 절감액 시뮬레이션
python diagnose.py --dry-run

# 2. 120일 시계열 기준 보수적 안전 마진(0.80)을 적용한 CUD 약정액 산출
python diagnose.py --project-id my-prod-project --lookback-days 120 --safety-margin 0.80

# 3. 특정 결제 계정 기준 분석 결과를 JSON으로 출력하여 FinOps 파이프라인 연동
python diagnose.py --billing-account-id 012345-6789AB-CDEF01 --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `BILLING_ACCOUNT_ID` | Cloud Billing 계정 ID | 기본 가명 `012345-6789AB-CDEF01` 또는 연결된 결제 계정 감지 |
| `LOOKBACK_DAYS` | 시계열 사용량 분석 기간(일) | 기본값 `90` 적용 |
| `SAFETY_MARGIN` | 최저 바닥선 안전 마진 계수 | 기본값 `0.85` 적용 |

모든 설정 값은 다음 5단계 계층형 우선순위에 따라 해석한다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-02** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자 > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트, 결제 계정 및 분석 파라미터를 확정한다. |
| **FR-02** | **BR-01** | **핵심 운영 지표 및 설정 상태 정밀 진단** | Cloud Run 서비스 구성(CPU 상시 할당, `min-instances`, 동시성) 사전 최적화 상태를 점검하고, 90일 시계열 최저 바닥선(Trough) 기반 최적 Compute Flexible CUD 약정액을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04** | **직관적 콘솔 조치 가이드 및 리소스 정리 안내** | 콘솔 추천액과 실질 최적 약정액 비교 표, 1년/3년 순 절감액, 결제 콘솔 Bare URL을 `report.md`에 출력한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 라벨링 적용** | 연관 Cloud Run 리소스 배포 가이드에 4대 표준 라벨을 누락 없이 주입한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 시간당 지출 지표(평균/피크/최저 바닥선), 콘솔 추천액 대비 최적 약정액 비교, 1년/3년 월간 순 절감액 및 사전 최적화 체크리스트를 포함한다.
- **검증 명령어**:
  - `python diagnose.py --help`: 7개 CLI 옵션 및 기본값 정상 출력 확인.
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 및 `report.md` 갱신 확인.

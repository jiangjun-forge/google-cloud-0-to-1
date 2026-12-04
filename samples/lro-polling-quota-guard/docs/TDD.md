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

# 기술 상세 설계서 (TDD): Google Cloud LRO 비동기 작업 폴링 쿼터 고갈 및 429 장애 진단 도구 (lro-polling-quota-guard)

본 문서는 `lro-polling-quota-guard` 도구의 요구 사항 추적성 매핑, CLI 호출 옵션 상세 명세, 환경 변수 계층형 폴백 규격, 기능적 기술 요구 사항(FR) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 런타임 토폴로지 및 비기능 거버넌스 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (다중 LRO 서비스 백그라운드 폴링 모델링) | **NFR-02** (가상 실행 모드) | **FR-01** (동시성 기반 LRO 폴링 트래픽 모델링) | `diagnose.py` (`simulate_lro_polling_load`) |
| **BR-02** (대시보드 지표 착시 규명 및 RCA) | **NFR-01** (크로스 플랫폼 실행) | **FR-02** (진단 리포트 및 RCA 출력) | `diagnose.py` (`render_assessment_table`, `render_rca_and_prescription`) |
| **BR-03** (클라이언트 SDK 즉각 조치 처방) | **NFR-01** (크로스 플랫폼 실행) | **FR-03** (SDK 커스텀 Polling 코드 스니펫 자동 생성) | `diagnose.py` (`render_rca_and_prescription`) |
| **BR-04** (엔터프라이즈 비동기 큐 분리 가이드) | **NFR-04** (리포트 절대 경로 저장) | **FR-04** (마크다운 진단 리포트 자동 생성) | `diagnose.py` (`build_markdown_report`, `save_markdown_report`) |
| **BR-05** (사내 거버넌스 4대 필수 라벨링) | **NFR-03** (자동 탐지 우선) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 GCP 모니터링 및 할당량 API 호출 없이 내장 가상 시나리오로 스모크 테스트를 수행한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 대상 Google Cloud 프로젝트 ID (미지정 시 활성 `gcloud` 설정 자동 감지). |
| `-c`, `--concurrency` | `int` | `CONCURRENCY` 또는 `12` | 예상 동시 비동기 배치 작업 수 (기본값: `12`). |
| `-l`, `--location` | `str` | `LOCATION` 또는 `us-central1` | API 리전 위치 (`us-central1` 또는 `asia-northeast3`). |
| `-s`, `--service` | `str` (`choices`) | `SERVICE_TYPE` 또는 `speech-to-text` | 진단 대상 비동기 LRO 서비스 (`speech-to-text`, `document-ai`, `video-intelligence`, `translation`). |

### 실전 호출 예시

```bash
# 1. 가상 시나리오로 Speech-to-Text V2 LRO 폴링 쿼터 고갈 시뮬레이션
python diagnose.py --dry-run

# 2. Document AI 배치 작업 동시성 20개 환경의 쿼터 소진율 진단
python diagnose.py --project my-prod-project --service document-ai --location us-central1 --concurrency 20

# 3. 서울 리전 Translation V3 파이프라인 폴링 부하 및 처방 생성
python diagnose.py -p my-prod-project -s translation -l asia-northeast3 -c 15
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `SERVICE_TYPE` | 점검 대상 비동기 LRO 서비스 유형 | `speech-to-text` |
| `LOCATION` | API 리전 위치 | `gcloud config get-value compute/region` 또는 `us-central1` |
| `CONCURRENCY` | 동시 실행 비동기 배치 작업 수 | `12` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **동시성 기반 LRO 폴링 트래픽 모델링** | 동시 작업 수 $N$에 대해 기본 SDK 폴링 호출량 $R_{default} = N \times 17 \text{ RPM}$ 및 최적화 폴링 호출량 $R_{opt} = N \times 2.5 \text{ RPM}$을 계산하고, 서비스별 할당량 대비 소진율에 따라 `CRITICAL_RISK`(100% 이상), `WARNING_RISK`(70% 이상), `SAFE`로 판정한다. |
| **FR-02** | **BR-02** | **진단 리포트 및 RCA 출력** | 주 작업 요청 쿼터 토큰과 `operation_requests` 쿼터 토큰을 구분한 매트릭스 표 및 429 오류 근본 원인 분석(RCA) 텍스트를 출력한다. |
| **FR-03** | **BR-03** | **SDK 커스텀 Polling 코드 스니펫 자동 생성** | `google.api_core.polling.DEFAULT_POLLING.with_delay(initial=15.0, maximum=30.0, multiplier=1.5)` 적용 코드 및 `GetOperationRequest` 비동기 큐 분리 스니펫을 출력한다. |
| **FR-04** | **BR-04** | **마크다운 진단 리포트 (`report.md`) 자동 생성** | 진단 실행 시 터미널 출력과 동일한 평가 지표 및 코드 처방전을 담은 `report.md` 파일을 스크립트 디렉터리 절대 경로에 자동 기록 및 갱신한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 라벨링 적용** | 비동기 LRO 파이프라인 연계 리소스 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=lro-polling-quota-guard`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 스크립트 디렉터리 절대 경로에 주 요청 RPM 대 `operation_requests` 폴링 RPM 대조표, 위험 등급 및 커스텀 폴링, 비동기 큐 처방 코드를 저장한다.
- **CLI 도움말 검증**: `python diagnose.py --help` 실행 시 6개 CLI 옵션과 설명이 오류 없이 출력되어야 한다.
- **가상 실행 스모크 검증**: `python diagnose.py --dry-run` 실행 시 종료 코드 `0`으로 완료되고 `report.md`가 생성되어야 한다.

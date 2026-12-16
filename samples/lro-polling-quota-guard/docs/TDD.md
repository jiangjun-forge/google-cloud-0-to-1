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

# 테스트 설계서 (TDD): Google Cloud LRO 비동기 작업 폴링 쿼터 고갈 및 429 장애 진단 도구 (lro-polling-quota-guard)

본 문서는 `lro-polling-quota-guard`의 기능 요구 사항(`FR-01`~`FR-05`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 동시성 기반 LRO 폴링 트래픽 모델링(`FR-01`), 주 요청 대 `operation_requests` RCA 매트릭스(`FR-02`), `google.api_core.polling` 커스텀 코드 스니펫 생성(`FR-03`), `report.md` 절대 경로 저장(`FR-04`), 4대 표준 라벨링(`FR-05`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 6개 플래그와 서비스 선택지(`speech-to-text`, `document-ai`, `video-intelligence`, `translation`) 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 API 호출 없이 기본/최적화 폴링 RPM 대조표와 위험 등급(`SAFE`/`WARNING_RISK`/`CRITICAL_RISK`) 산출을 확인한다.
  - **서비스 및 동시성 분기 검증**: `-s`, `-c`, `-l` 오버라이드에 따른 임계치 등급 전환을 검증한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **FR-01** (동시성 기반 LRO 폴링 트래픽 모델링) | **TC-01** | `diagnose.py` (`simulate_lro_polling_load`) |
| **FR-02** (진단 리포트 및 RCA 출력) | **TC-02** | `diagnose.py` (`render_assessment_table`, `render_rca_and_prescription`) |
| **FR-03** (SDK 커스텀 Polling 코드 스니펫 자동 생성) | **TC-03** | `diagnose.py` (`render_rca_and_prescription`) |
| **FR-04** (비동기 큐 분리 가이드 및 마크다운 리포트 자동 생성) | **TC-04** | `diagnose.py`, `report.md` |
| **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | **TC-05** | `diagnose.py`, `README.md` |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **NFR-01** (크로스 플랫폼 순수 Python 직접 실행) | **TC-NFR-01** | `diagnose.py` |
| **NFR-02** (가상 실행 모드 `--dry-run`) | **TC-NFR-02** | `diagnose.py`, `report.md` |
| **NFR-03** (자동 탐지 우선) | **TC-NFR-03** | `diagnose.py` |
| **NFR-04** (리포트 절대 경로 저장 보장) | **TC-NFR-04** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: 동시성 기반 LRO 폴링 트래픽 모델링 및 등급 판정 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **실행 명령**: `python diagnose.py --dry-run -s document-ai -l us-central1 -c 20`
- **기대 결과 (Pass 기준)**: 동시성 20 기준 기본 폴링(340 RPM), 최적화 폴링(50 RPM) 수치와 할당량 소진율에 따른 `CRITICAL_RISK`/`WARNING_RISK`/`SAFE` 등급이 정확히 산출된다.

### TC-02: 대시보드 지표 착시 규명 및 RCA 브리핑 출력 검증
- **검증 대상**: `FR-02`
- **사전 조건**: Python 3.11+ 공용 가상 환경.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 주 작업 요청 쿼터와 `operation_requests` 쿼터 분리 대조표 및 429 오류 근본 원인 분석(RCA) 브리핑이 출력된다.

### TC-03: SDK 커스텀 지수 백오프 Polling 코드 스니펫 생성 검증
- **검증 대상**: `FR-03`
- **사전 조건**: Python 3.11+ 공용 가상 환경.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `google.api_core.polling.DEFAULT_POLLING.with_delay(initial=15.0, maximum=30.0, multiplier=1.5)` 적용 코드 스니펫이 터미널 및 리포트에 출력된다.

### TC-04: 비동기 큐 분리 가이드 및 `report.md` 자동 생성 검증
- **검증 대상**: `FR-04`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: Cloud Tasks/Pub/Sub 기반 `GetOperationRequest` 비동기 큐 분리 가이드와 진단 지표를 담은 `report.md`가 자동 생성 및 갱신된다.

### TC-05: 사내 거버넌스 4대 필수 라벨링 적용 검증
- **검증 대상**: `FR-05`
- **사전 조건**: `TC-04` 실행 후 생성된 `report.md` 및 `README.md` 존재.
- **실행 명령**: `report.md`, `README.md`, `diagnose.py` 내 연계 리소스 라벨링 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=lro-polling-quota-guard`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

### TC-NFR-01: 크로스 플랫폼 순수 Python 단일 실행 및 CLI 계약 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 외부 쉘 래퍼(`run.sh`)가 없는 Python 3.11+ 터미널 환경.
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0을 반환하며 6개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `-c`/`--concurrency`, `-l`/`--location`, `-s`/`--service`)와 기본값이 누락 없이 출력된다.

### TC-NFR-02: 가상 실행 모드(`--dry-run`) 및 비식별화 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: GCP 인증 및 외부 API 호출이 없는 로컬 실행 환경.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 종료 코드 0으로 즉시 완료되며 실제 사내 프로젝트 ID 및 PII 잔존 0건(`sample-project-id` 가명 사용)이다.

### TC-NFR-03: 계층형 자동 탐지 우선(Auto-Discovery First) 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: CLI 인자가 일부 생략되고 `.env` 또는 `gcloud config`가 구성된 환경(또는 비대화형 쉘).
- **실행 명령**: `python diagnose.py --dry-run < /dev/null`
- **기대 결과 (Pass 기준)**: `CLI 인자 > .env > gcloud config > 기본값` 우선순위로 자동 탐지하며 비대화형 환경에서 입력 대기(Hang) 없이 동작한다.

### TC-NFR-04: 리포트 절대 경로 저장 보장 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: 스크립트 디렉터리 외부 작업 디렉터리(예: `/tmp`)에서 실행하는 환경.
- **실행 명령**: `cd /tmp && python <SAMPLE_DIR>/diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실행 `cwd`(`/tmp`)와 무관하게 `<SAMPLE_DIR>/report.md` 절대 경로에 리포트가 정확히 저장된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 GCP 모니터링 및 할당량 API 호출 없이 내장 가상 시나리오로 스모크 테스트를 수행한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 대상 Google Cloud 프로젝트 ID (미지정 시 활성 `gcloud` 설정 자동 감지). |
| `-c`, `--concurrency` | `int` | `CONCURRENCY` 또는 `12` | 예상 동시 비동기 배치 작업 수 (기본값: `12`). |
| `-l`, `--location` | `str` | `LOCATION` 또는 `us-central1` | API 리전 위치 (`us-central1` 또는 `asia-northeast3`). |
| `-s`, `--service` | `str` (`choices`) | `SERVICE_TYPE` 또는 `speech-to-text` | 진단 대상 비동기 LRO 서비스 (`speech-to-text`, `document-ai`, `video-intelligence`, `translation`). |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 시나리오로 Speech-to-Text V2 LRO 폴링 쿼터 고갈 시뮬레이션
python diagnose.py --dry-run

# 2. Document AI 배치 작업 동시성 20개 환경의 쿼터 소진율 진단
python diagnose.py --project my-prod-project --service document-ai --location us-central1 --concurrency 20

# 3. 서울 리전 Translation V3 파이프라인 폴링 부하 및 처방 생성
python diagnose.py -p my-prod-project -s translation -l asia-northeast3 -c 15
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **모의 데이터**: `--dry-run` 실행 시 내장 LRO 서비스별 할당량 모델과 가명 프로젝트 `sample-project-id`를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-05`, `TC-NFR-01`~`TC-NFR-04` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 PII 잔존 0건.

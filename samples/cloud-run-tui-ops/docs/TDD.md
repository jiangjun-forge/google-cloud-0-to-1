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

# 테스트 설계서 (TDD): Cloud Run 다수 서비스 TUI 운영 및 카나리 롤백 가드 (`cloud-run-tui-ops`)

본 문서는 `cloud-run-tui-ops`의 기능 요구 사항(`FR-01`~`FR-07`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-07`)은 `TC-01`~`TC-07`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-04`)은 `TC-NFR-01`~`TC-NFR-04`로 독립 검증하며, `tests/test_diagnose.py`에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 `gcloud`, `gcrun` 및 네트워크 호출 없이 모의 Cloud Run 플릿 3종으로 Advisor 판정, 카나리 단계·롤백 기준, Watch 경보, `report.md` 저장 및 `--json` 출력을 단언한다.
- **격리 실행 및 비식별화 검증**: `pytest` `tmp_path` 복사본을 사용해 저장소 내 원본 `report.md`를 변조하지 않으며, 실환경 프로젝트 ID 및 PII 미노출을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **FR-01** (계층형 환경 설정 및 기본 리전 확정) | **TC-01** | `diagnose.py` (`build_parser`, `resolve_runtime_config`) |
| **FR-02** (로컬 `gcrun` 바이너리 탐지 및 설치 처방) | **TC-02** | `diagnose.py` (`detect_gcrun_binary`) |
| **FR-03** (Cloud Run 서비스 플릿 및 Advisor 진단) | **TC-03** | `diagnose.py` (`simulate_dry_run_diagnostic`) |
| **FR-04** (가드형 카나리 트래픽 단계 및 자동 롤백 계획) | **TC-04** | `diagnose.py` (`simulate_dry_run_diagnostic`) |
| **FR-05** (서비스별 5xx 오류율 `watch` 경보 판정) | **TC-05** | `diagnose.py` (`simulate_dry_run_diagnostic`) |
| **FR-06** (표준 `report.md` 저장 및 `--json` 구조화 출력) | **TC-06** | `diagnose.py` (`render_markdown_report`, `main`) |
| **FR-07** (`gcloud` 처방 명령 내 4대 표준 라벨 주입) | **TC-07** | `diagnose.py` (`STANDARD_LABELS`, `labels_cli_flag`) |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **NFR-01** (읽기 전용 최소 권한 및 비파괴 원칙) | **TC-NFR-01** | `diagnose.py` |
| **NFR-02** (순수 Python 3 표준 라이브러리 실행) | **TC-NFR-02** | `diagnose.py`, `requirements.txt` |
| **NFR-03** (외부 호출 없는 결정론적 가상 실행) | **TC-NFR-03** | `diagnose.py` (`--dry-run`) |
| **NFR-04** (비식별화 및 절대 경로 리포트 저장) | **TC-NFR-04** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (`TC-01`~`TC-07`, `TC-NFR-01`~`TC-NFR-04`)

### TC-01: 계층형 CLI 인자 및 기본 리전(`asia-northeast3`) 해석 검증
- **검증 대상**: `FR-01`
- **사전 조건**: `diagnose.py` 실행 가능 상태.
- **실행 명령**: `python diagnose.py --help` 및 `python diagnose.py --dry-run -r asia-northeast3 -s orders-api --json`
- **기대 결과**: 전체 10개 CLI 옵션이 노출되고 기본 리전 `asia-northeast3` 및 지정 서비스 `orders-api`가 반영된다.

### TC-02: `gcrun` 미설치 환경 탐지 및 설치 처방 생성 검증
- **검증 대상**: `FR-02`
- **사전 조건**: 존재하지 않는 경로(`GCRUN_BIN`) 또는 `PATH` 미포함 상태.
- **실행 명령**: `detect_gcrun_binary("/nonexistent/gcrun")` 호출
- **기대 결과**: `installed=False`와 함께 `brew install zitrocy/tap/gcrun` 및 GitHub Releases 다운로드 명령을 반환한다.

### TC-03: 모의 Cloud Run 플릿 및 Advisor 등급 판정 검증
- **검증 대상**: `FR-03`
- **사전 조건**: 없음 (`--dry-run` 내장 모의 데이터 사용).
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과**: `orders-api`(`WARN`), `checkout-worker`(`FAIL`), `catalog-gateway`(`PASS`) 3개 서비스 플릿 진단이 반환된다.

### TC-04: 커스텀 카나리 단계 및 롤백 임계치 반영 검증
- **검증 대상**: `FR-04`
- **사전 조건**: 없음.
- **실행 명령**: `python diagnose.py --dry-run -s orders-api --steps 5,25,100 --max-error-rate 1.5 --json`
- **기대 결과**: `canary_plan.steps`가 `["5", "25", "100"]`이고 `max_error_rate_pct`가 `1.5`이며 `gcrun canary ... --dry-run` 명령이 생성된다.

### TC-05: 5xx 오류율 `watch` 임계치 초과 경보 판정 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 모의 서비스 `checkout-worker`의 `error_rate_5xx_pct=2.8%`.
- **실행 명령**: `python diagnose.py --dry-run --max-error-rate 2.0 --json`
- **기대 결과**: `watch_alerts`에서 `checkout-worker`는 `alert_triggered=True`, 나머지 2개 서비스는 `False`로 판정된다.

### TC-06: `report.md` 자동 생성 및 원작자 레퍼런스 포함 검증
- **검증 대상**: `FR-06`
- **사전 조건**: 격리된 `tmp_path` 복사본 작업 환경.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과**: `report.md`에 Apache-2.0 고지 헤더, `ChiYoung Choi`, `https://github.com/zitrocy/gcrun`, 플릿 표 및 카나리 처방이 기록된다.

### TC-07: 처방 명령 내 4대 표준 리소스 라벨 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: 없음.
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과**: `remediation_commands`의 `gcloud run services update` 명령에 `managed-by=google-cloud-0-to-1,scenario=cloud-run-tui-ops,env=sample,created-by=customer-engineer`가 포함된다.

### TC-NFR-01: 읽기 전용 안전성 및 무변경 경계 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: `--dry-run` 실행 환경.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과**: 종료 코드 `0`으로 완료되며 클라우드 변경 명령을 직접 실행하지 않는다.

### TC-NFR-02: 비대화형 파이프 호환성 및 무의존 실행 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: `stdin=/dev/null` 비대화형 환경.
- **실행 명령**: `python diagnose.py --dry-run < /dev/null`
- **기대 결과**: 표준 라이브러리만으로 프로세스 멈춤 없이 즉시 종료한다.

### TC-NFR-03: 가상 실행 1초 이내 결정론적 완료 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: 없음.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과**: 외부 네트워크 없이 1초 이내에 완료된다.

### TC-NFR-04: 프로젝트 ID 가명화 및 외부 CWD 절대 경로 저장 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: 샘플 디렉터리 외부 경로에서 `diagnose.py` 호출.
- **실행 명령**: `cd /tmp && python <SAMPLE_DIR>/diagnose.py --dry-run`
- **기대 결과**: 출력과 `report.md`에 `sample-project-id` 가명이 사용되며 `report.md`가 `/tmp`가 아닌 `<SAMPLE_DIR>/report.md`에 저장된다.

---

## 4. 기본 옵션 외 세부 CLI 호출 옵션 명세

| 옵션 | 기본값 | 설명 |
| :--- | :--- | :--- |
| `--dry-run` | `False` | 외부 GCP 및 `gcrun` 호출 없이 모의 플릿으로 시뮬레이션 실행 |
| `--config` | `False` | 대화형 마법사로 `.env` 설정 파일 생성 |
| `-p`, `--project` | 자동 탐지 | 대상 Google Cloud 프로젝트 ID 명시 |
| `-r`, `--region` | `asia-northeast3` | Cloud Run 배포 리전 지정 |
| `-s`, `--service` | 전체 스캔 | 특정 Cloud Run 서비스 이름 필터 |
| `--mode` | `all` | 실행 모드 선택 (`all`, `advisor`, `canary`, `watch`) |
| `--steps` | `10,30,100` | 카나리 트래픽 전환 단계 비율(%) |
| `--max-error-rate` | `2.0` | 카나리 롤백 및 `watch` 경보 5xx 허용 임계치(%) |
| `--json` | `False` | 표준 출력으로 구조화 JSON 반환 |
| `--output` | `<SAMPLE_DIR>/report.md` | 마크다운 리포트 저장 경로 재지정 |

---

## 5. 합격 기준 (Acceptance Criteria)

- `pytest tests/test_diagnose.py` 실행 시 `TC-01`~`TC-07`, `TC-NFR-01`~`TC-NFR-04` 이상 전수 통과(`0 failed`, `0 skipped`).
- `gcp-waf-linter` `R-01` 교차 참조 완전성 `PASS` (유령 ID 및 고아 ID `0`건).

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

# 테스트 설계서 (TDD): CodeMender Git 푸시 사전 보안 검수 가드레일

본 문서는 `codemender-pre-push-guard`의 기능 요구 사항(`FR-01`~`FR-05`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-05`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-05`)은 `TC-01`~`TC-05`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-04`)은 `TC-NFR-01`~`TC-NFR-04`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 CodeMender 서버 호출 없이 `cm` 버전, `cm health`, `pre-push` 훅 합성, `report.md` 생성 및 4대 표준 라벨을 각각 단언한다.
- **비파괴 및 훅 스크립트 안전성 검증**: 표준 라이브러리 단독 실행, `--install-hook` 미지정 시 로컬 훅 미변경 및 CWE-78 쉘 인젝션 방어 이스케이프를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (`cm --version` 및 `cm health` 환경 인가 진단) | **TC-01** | CodeMender CLI 버전, 인증, 엔드포인트 도달성 4대 항목 진단 검증 |
| **FR-02** (`.git/hooks/pre-push` 훅 자동 설치 및 실행 권한 부여) | **TC-02** | `--dry-run --install-hook` 훅 설치 경로 및 스크립트 생성 검증 |
| **FR-03** (`--diff --quick` 경량 검수 명령 쉘 안전 합성) | **TC-03** | 커스텀 `--location`, `--model`, `--fail-on`, `--path` 안전 이스케이프 합성 검증 |
| **FR-04** (`report.md` 표준 마크다운 리포트 자동 덮어쓰기) | **TC-04** | 스크립트 디렉터리 절대 경로 `report.md` 자동 생성 및 갱신 검증 |
| **FR-05** (연계 CI/CD 가이드 내 4대 표준 라벨 주입) | **TC-05** | 출력 및 `report.md` 내 4대 표준 라벨 플래그 포함 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (표준 라이브러리 단독 무의존 실행) | **TC-NFR-01** | 외부 PyPI 패키지 없이 `python diagnose.py --help` 8개 옵션 출력 검증 |
| **NFR-02** (기본 진단 모드 로컬 Git 훅 비파괴 경계) | **TC-NFR-02** | `--install-hook` 미지정 및 비대화형 파이프 입력 시 로컬 훅 미변경 검증 |
| **NFR-03** (외부 호출 없는 결정론적 가상 실행) | **TC-NFR-03** | 인증 미구성 환경에서 `--dry-run` 1초 이내 종료 코드 `0` 완주 검증 |
| **NFR-04** (실환경 프로젝트 ID 및 PII 비식별화) | **TC-NFR-04** | `sample-project-id` 가명 유지 및 실환경 프로젝트 ID, PII 0건 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: CodeMender CLI 및 인가 상태 4대 항목 진단 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `cm` 설치, 인증, `aiplatform.googleapis.com` 도달성, 프로젝트 인가 4개 항목이 `PASS`로 진단 출력된다.

### TC-02: Git `pre-push` 훅 자동 설치 경로 시뮬레이션 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --install-hook`
- **기대 결과 (Pass 기준)**: 실제 `.git/hooks/pre-push`를 덮어쓰지 않고 훅 설치 절차 및 차단 게이트 스크립트 생성이 종료 코드 `0`으로 검증된다.

### TC-03: `--diff --quick` 경량 검수 명령 및 커스텀 파라미터 합성 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --location global --model gemini-4-hydrogen --fail-on CRITICAL,HIGH --path src/`
- **기대 결과 (Pass 기준)**: 지정 리전, 모델, 심각도 임계치 및 대상 경로가 CWE-78 쉘 인젝션 없이 안전하게 이스케이프되어 경량 검수 명령에 반영된다.

### TC-04: 마크다운 진단 리포트(`report.md`) 자동 생성 검증
- **검증 대상**: `FR-04`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 파일 확인
- **기대 결과 (Pass 기준)**: 스크립트 디렉터리 절대 경로에 4대 진단 결과와 수동 검수 명령이 담긴 `report.md`가 자동 생성(덮어쓰기)된다.

### TC-05: 4대 표준 리소스 라벨링 주입 검증
- **검증 대상**: `FR-05`
- **사전 조건**: **TC-04** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=codemender-pre-push-guard`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 누락 없이 포함된다.

### TC-NFR-01: Python 3 표준 라이브러리 단독 무의존 실행 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 외부 PyPI 패키지 미설치 Python 3 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 외부 패키지 의존 오류 없이 종료 코드 `0`을 반환하며 8개 CLI 옵션 및 기본값이 정상 출력된다.

### TC-NFR-02: 기본 진단 모드 로컬 Git 훅 비파괴 및 비대화형 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기 없이 종료 코드 `0`을 반환하며 로컬 `.git/hooks/pre-push` 파일을 생성하거나 변조하지 않는다.

### TC-NFR-03: 외부 호출 없는 결정론적 가상 실행 성능 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: GCP 인증 미구성 또는 오프라인 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 CodeMender API 호출 없이 1초 이내에 종료 코드 `0`으로 완료된다.

### TC-NFR-04: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-04** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명이 유지되며 실환경 프로젝트 ID 및 실명 PII가 0건임을 확인한다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 API 호출 없이 내장 모의 데이터로 사전 검수 파이프라인 시뮬레이션을 실행한다. |
| `--config` | `bool` (플래그) | `False` | 대화형 환경 설정 마법사를 실행하고 `.env` 파일에 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 대상 Google Cloud 프로젝트 ID를 지정한다. |
| `--fail-on` | `str` | `CRITICAL,HIGH` | 푸시 차단 심각도 임계치를 콤마로 구분하여 지정한다. |
| `--install-hook` | `bool` (플래그) | `False` | 현재 Git 저장소의 `.git/hooks/pre-push` 훅 스크립트를 설치한다. |
| `--location` | `str` | `global` | CodeMender 호출 리전을 지정한다. |
| `--model` | `str` | `gemini-4-hydrogen` | CodeMender 스캔 모델 ID를 지정한다. |
| `--path` | `str` | `.` | 검수 대상 경로 또는 파일을 지정한다. |

### 테스트 조합 호출 예시

```bash
# 1. 현재 Git 저장소에 CRITICAL,HIGH 차단 정책이 반영된 pre-push 훅 자동 설치
python diagnose.py --install-hook --fail-on CRITICAL,HIGH --model gemini-4-hydrogen

# 2. 특정 프로젝트 및 하위 소스 경로 대상 실시간 인증 및 훅 상태 점검
python diagnose.py -p my-devsecops-project --location global --path src/
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 모의 `cm` 버전 및 `HEALTHY` 엔드포인트 응답 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-05** 및 **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. `--install-hook` 미지정 시 로컬 `.git/hooks/pre-push` 미변경 보장.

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

본 문서는 `codemender-pre-push-guard`의 기능 요구 사항(`FR-01`~`FR-04`) 및 비기능 요구 사항(`NFR-01`~`NFR-02`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 및 무의존 실행 검증**: 외부 PyPI 패키지 없이 Python 3 표준 라이브러리만으로 `--help` 및 8개 CLI 옵션 파싱을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 CodeMender 서버 호출 없이 `cm` 버전, `cm health`, `pre-push` 훅 구성 및 모의 차단 시뮬레이션을 1초 이내에 검증한다.
- **훅 스크립트 안전성 검증**: `build_pre_push_hook_script()`가 CWE-78 쉘 인젝션 없이 안전하게 인자를 이스케이프하고 `--diff --quick --fail-on=CRITICAL,HIGH` 게이트를 생성함을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (`cm --version` 및 `cm health` 점검) | **TC-02**, **TC-03** | `--dry-run` 및 커스텀 `--location`/`--path` 점검 확인 |
| **FR-02** (`.git/hooks/pre-push` 훅 자동 설치) | **TC-04** | `--dry-run --install-hook` 시 훅 설치 경로 안전 검증 |
| **FR-03** (`--diff --quick` 경량 검수 명령 합성) | **TC-02**, **TC-04** | `--fail-on=CRITICAL,HIGH --model=gemini-4-hydrogen` 명령 생성 확인 |
| **FR-04** (`report.md` 자동 생성 및 4대 라벨 기록) | **TC-02**, **TC-05** | `report.md` 갱신, 4대 표준 라벨 및 가명화 확인 |
| **NFR-01**, **NFR-02** (무의존 실행성, 비파괴 및 비식별화) | **TC-01**, **TC-02**, **TC-06** | 표준 라이브러리 단독 실행 및 로컬 훅 미변경 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: Python 3 표준 라이브러리
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 8개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 4대 보안 점검 검증
- **검증 대상**: `FR-01`, `FR-03`, `FR-04`, `NFR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 1초 내 종료 코드 `0` 반환, `sample-project-id` 기준 4개 항목 `PASS` 출력 및 `report.md` 생성

### TC-03: 커스텀 리전, 모델, 심각도 임계치 및 대상 경로 옵션 검증
- **검증 대상**: `FR-01`, `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --location global --model gemini-4-hydrogen --fail-on CRITICAL,HIGH --path src/`
- **기대 결과 (Pass 기준)**: 지정 리전, 모델, 심각도 임계치, 검수 대상 경로 정상 반영

### TC-04: 가상 실행 모드 Git pre-push 훅 합성 로직 검증
- **검증 대상**: `FR-02`, `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --install-hook`
- **기대 결과 (Pass 기준)**: 가상 실행에서 실제 `.git/hooks/pre-push`를 덮어쓰지 않고 훅 스크립트 합성 로직 검증

### TC-05: 4대 표준 라벨링 및 비식별화 감사 검증
- **검증 대상**: `FR-04`, `NFR-02`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 4대 표준 라벨 포함, 실환경 프로젝트 ID 및 PII 0건 확인

### TC-06: 비대화형 파이프 입력 방어 및 로컬 훅 비파괴 검증
- **검증 대상**: `NFR-01`, `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환 및 로컬 Git 훅 미변경 확인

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
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. `--install-hook` 미지정 시 로컬 `.git/hooks/pre-push` 미변경 보장.

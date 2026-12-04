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

# 기술 상세 설계서 (TDD): CodeMender Git 푸시 사전 보안 검수 가드레일

본 문서는 `codemender-pre-push-guard`의 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 규격, 기능적 기술 요구 사항(`FR-01`~`FR-04`) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 4계층 런타임 토폴로지, 시퀀스 다이어그램 및 비기능 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (CodeMender CLI 및 인가 상태 진단) | **NFR-01** (무의존 실행성) | **FR-01** (`cm --version` 및 `cm health` 점검) | `diagnose.py` (`run_diagnostics`) |
| **BR-02** (Git `pre-push` 심각도 차단 게이트) | **NFR-01** (무의존 실행성) | **FR-02** (`.git/hooks/pre-push` 훅 자동 설치) | `diagnose.py` (`install_git_pre_push_hook`) |
| **BR-03** (경량 변경분 검수 스크립트 생성) | **NFR-02** (비파괴/비식별화) | **FR-03** (`--diff --quick` 경량 검수 명령 합성) | `diagnose.py` (`build_pre_push_hook_script`) |
| **BR-04** (진단 리포트 및 4대 표준 라벨 기록) | **NFR-02** (비파괴/비식별화) | **FR-04** (`report.md` 자동 생성 및 덮어쓰기) | `diagnose.py` (`generate_markdown_report`), `report.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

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

### 실전 호출 예시

```bash
# 1. 가상 시뮬레이션으로 CodeMender 가드레일 진단 및 report.md 검증
python diagnose.py --dry-run

# 2. 현재 Git 저장소에 CRITICAL,HIGH 차단 정책이 반영된 pre-push 훅 자동 설치
python diagnose.py --install-hook --fail-on CRITICAL,HIGH --model gemini-4-hydrogen

# 3. 특정 프로젝트 및 하위 소스 경로 대상 실시간 인증 및 훅 상태 점검
python diagnose.py -p my-devsecops-project --location global --path src/
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `LOCATION` | CodeMender API 호출 리전 | 기본값 `global` 적용 |
| `CM_MODEL` | CodeMender 스캔 모델 ID | 기본값 `gemini-4-hydrogen` 적용 |
| `CM_FAIL_ON` | 푸시 차단 심각도 임계치 | 기본값 `CRITICAL,HIGH` 적용 |
| `CM_TARGET_PATH` | 검수 대상 경로 또는 파일 | 기본값 `.` 적용 |

모든 설정 값은 다음 5단계 계층형 우선순위에 따라 해석한다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

- **FR-01 (`run_diagnostics`)**: `cm --version` 및 `cm health --plain -y` 실행으로 CodeMender CLI 설치 여부, `aiplatform.googleapis.com` 도달성, 프로젝트 인가 상태를 점검한다.
- **FR-02 (`install_git_pre_push_hook`)**: `--install-hook` 지정 시 `.git/hooks/pre-push`에 `--fail-on=CRITICAL,HIGH` 차단 게이트 스크립트를 설치하고 실행 권한(`chmod +x`)을 부여한다.
- **FR-03 (`build_pre_push_hook_script`)**: `cm find <path> --diff --quick -y --plain --fail-on=<fail_on> --model=<model>` 경량 검수 명령을 생성한다.
- **FR-04 (`generate_markdown_report`)**: 진단 결과, 수동 검수 명령어 및 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 `report.md`로 저장한다.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물**: 진단 리포트(`report.md`), 선택적 설치 시 `.git/hooks/pre-push` 훅 스크립트.
- **검증 명령어**:
  - `python diagnose.py --help`: 8개 CLI 옵션 및 기본값 정상 출력 확인.
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 및 `report.md` 갱신 확인.

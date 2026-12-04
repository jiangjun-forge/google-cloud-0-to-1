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

# 기술 상세 설계서 (TDD): 구형 Gemini SDK 탐색 및 신규 SDK 마이그레이션 진단기 (gemini-legacy-sdk-scanner)

본 문서는 로컬 소스 코드 디렉터리에서 구형 Gemini SDK(`google.generativeai`, `vertexai.generative_models`) 호출 부위를 정적 탐색하고 최신 `google-genai` 통일 SDK 전환 가이드를 생성하는 `gemini-legacy-sdk-scanner`의 CLI 옵션, 환경 변수, 기능 구현 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 토폴로지와 시퀀스 및 비기능 거버넌스 규약은 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (BR-*) | SDD (NFR-*) | TDD (FR-*) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 스캔 경로 확정) | `diagnose.py` |
| **BR-02** (구형 SDK 및 모델명 정적 탐색) | **NFR-01** (최소 권한 준수) | **FR-02** (AST/정규식 기반 구형 SDK 호출 검출) | `diagnose.py` |
| **BR-03** (가상 실행 스모크 테스트 지원) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` |
| **BR-04** (신규 `google-genai` 마이그레이션 가이드) | **NFR-04** (4대 표준 리소스 라벨링) | **FR-04** (1:1 코드 변환 스니펫 및 리포트 생성) | `diagnose.py`, `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-04** (4대 표준 리소스 라벨링) | **FR-05** (4대 필수 표준 라벨링 주입) | `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 스캔 없이 가상 모의 취약 코드를 기반으로 리포트 시뮬레이션 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project` | `str` | `PROJECT_ID` 또는 `""` | 대상 Google Cloud 프로젝트 ID (선택 사항) |
| `-p`, `--path` | `str` | `SCAN_PATH` 또는 `.` | 스캔 대상 소스 코드 디렉터리 경로 |

### 실전 호출 예시

```bash
# 1. 특정 백엔드 서비스 디렉터리 정적 스캔 및 report.md 생성
python diagnose.py -p ./services/chat_backend

# 2. 프로젝트 ID를 명시하여 상위 모노레포 전수 감사
python diagnose.py --path /path/to/monorepo --project my-gcp-project

# 3. 실제 파일 스캔 없이 내장 모의 취약 코드로 마이그레이션 리포트 검증
python diagnose.py --dry-run
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `SCAN_PATH` | 정적 스캔 대상 소스 코드 디렉터리 경로 | `-p`/`--path` 미지정 시 참조, 최종 기본값 `.` (현재 디렉터리) |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID (선택 사항) | `--project` 미지정 시 `gcloud config get-value project` 자동 감지 |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **계층형 환경 설정 및 스캔 경로 확정** | CLI 인자(`--config`, `--dry-run`, `-p`/`--path`, `--project`) > `.env` > 기본값(`.`) 순으로 스캔 대상 경로를 확정한다. |
| **FR-02** | **BR-02** | **AST/정규식 기반 구형 SDK 호출 검출** | `.py`, `.sh`, `.ipynb` 파일을 재귀 순회하여 `google.generativeai`, `vertexai.generative_models`, `genai.configure`, `GenerativeModel` 호출 위치와 행 번호를 검출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 로컬 파일 탐색을 우회하고 내장 모의 취약 코드를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04** | **신규 `google-genai` 1:1 마이그레이션 처방** | 검출된 파일과 라인마다 `from google import genai`, `genai.Client()`, `client.models.generate_content(model="gemini-4-hydrogen", ...)` 전환 코드를 터미널과 `report.md`에 출력한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 표준 라벨링 주입** | 신규 SDK 기반 클라우드 리소스 및 마이그레이션 파이프라인 생성 시 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-legacy-sdk-scanner`, `env=sample`, `created-by=customer-engineer`)을 반영한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 리포트 (`report.md`)**: 실행 시 현재 디렉터리에 자동 생성 및 덮어쓰기되며, 검출된 파일 목록, 행 번호, 원문 코드 및 신규 `google-genai` 전환 비교표를 포함한다.
- **검증 절차**:
  - `python diagnose.py --help`: 전체 4개 CLI 플래그와 도움말 출력 정상 확인
  - `python diagnose.py --dry-run`: 실제 디렉터리 스캔 없이 종료 코드 0 반환 및 모의 취약 코드 기반 `report.md` 생성 확인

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

# 기술 상세 설계서 (TDD): Gemini Enterprise 크로스 조직 커스텀 에이전트 연동 및 조직 정책 진단기 (`gemini-enterprise-agent-resolver`)

본 문서는 `gemini-enterprise-agent-resolver` 도구의 CLI 인터페이스, 환경 변수 폴백 규격, 기능 요구 사항(FR-01~) 및 산출물 검증 기준을 정의한다. 비즈니스 배경은 [BRD](BRD.md)에서, 4계층 시스템 토폴로지와 시퀀스 다이어그램 및 비기능 거버넌스(NFR-01~)는 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` |
| **BR-02** (크로스 프로젝트 4대 핵심 정책 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` |
| **BR-03** (가상 실행 스모크 테스트 지원) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` |
| **BR-04** (원클릭 복구 처방 및 리소스 정리 가이드) | **NFR-04** (표준 리소스 라벨링) | **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리) | `diagnose.py`, `report.md` |
| **BR-05** (표준 리소스 라벨링 적용 의무화) | **NFR-04** (표준 리소스 라벨링) | **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 실제 GCP 호출 없이 가상 샘플 데이터로 Cross-Org 연동을 진단한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `-p`, `--project` | `str` | `None` | 대상 GCP 프로젝트 ID(Gemini Enterprise 프로젝트 지정). |
| `--agent-project` | `str` | `sample-agent-project` (`AGENT_PROJECT_ID`) | 커스텀 에이전트가 호스팅된 Agent Engine 프로젝트 ID. |
| `--engine-id` | `str` | `8492049182740192841` (`REASONING_ENGINE_ID`) | Agent Engine 고유 리소스 ID. |
| `--ge-project` | `str` | `None` (`GE_PROJECT_ID`) | Gemini Enterprise 웹 앱 프로젝트 ID. |
| `--json` | flag (`bool`) | `False` | 진단 결과를 JSON 포맷으로 표준 출력한다. |

### 실전 호출 예시

```bash
# 1. 가상 실행 스모크 테스트
python diagnose.py --dry-run

# 2. 크로스 프로젝트/크로스 조직 연동 정밀 진단
python diagnose.py --ge-project proj-ge-portal --agent-project proj-custom-agent --engine-id 1234567890123456789

# 3. 자동화 검증용 JSON 출력
python diagnose.py --dry-run --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

설정값은 다음 5단계 우선순위로 확정된다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 기본 GCP 프로젝트 ID | `-p`/`--project` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `GE_PROJECT_ID` | Gemini Enterprise 웹 앱 프로젝트 ID | `--ge-project` > `-p`/`--project` > `.env` > `PROJECT_ID` |
| `AGENT_PROJECT_ID` | 커스텀 에이전트 호스팅 프로젝트 ID | `--agent-project` > `.env` > 기본값 `sample-agent-project` |
| `LOCATION` | Agent Engine 및 API 리전 | `.env` > `gcloud config` > 기본값 `global` |
| `REASONING_ENGINE_ID` | 대상 Agent Engine 리소스 고유 ID | `--engine-id` > `.env` > 기본값 `8492049182740192841` |

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자(`--agent-project`, `--config`, `--dry-run`, `--engine-id`, `--ge-project`, `--json`, `-p`/`--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 양측 프로젝트와 엔진 ID를 확정한다. |
| **FR-02** | **BR-02** | **핵심 운영 지표 및 설정 상태 정밀 진단** | 양측 프로젝트의 조직 계보, `constraints/iam.allowedPolicyMemberDomains` DRS 정책, GE 서비스 에이전트의 `roles/aiplatform.user` 바인딩, Agent Engine 식별자 규격 및 VPC-SC 경계를 진단하여 `PASS`/`WARN`/`CRITICAL` 등급을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04, BR-05** | **직관적 콘솔 조치 가이드 및 리소스 정리 안내** | 진단 결과 하단에 Google Cloud Console 조치 URL(Bare URL 표준), 크로스 프로젝트 IAM 바인딩/DRS 예외 복구 명령어 및 4대 표준 라벨을 출력한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 실행 시 동일 디렉터리에 `report.md`를 자동 생성 및 덮어쓰기하며, 4대 정책 진단 매트릭스, 크로스 프로젝트 IAM 바인딩 명령어, DRS 예외 적용 가이드 및 회수(Teardown) 명령을 포함한다.
- **스모크 테스트 검증**:
  - `python diagnose.py --help` 실행 시 종료 코드 0과 함께 전체 CLI 옵션이 출력되어야 한다.
  - `python diagnose.py --dry-run` 실행 시 외부 API 호출 없이 `sample-ge-project` / `sample-agent-project` 가명으로 `report.md`가 정상 생성되어야 한다.

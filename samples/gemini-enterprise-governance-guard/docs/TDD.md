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

# 기술 상세 설계서 (TDD): Gemini Enterprise 에이전트 마켓플레이스 차단 및 사내 거버넌스 진단기 (gemini-enterprise-governance-guard)

본 문서는 Gemini Enterprise 환경에서 외부 공개 에이전트 마켓플레이스 접근 차단, 미승인 스킬 체이닝 탐지 및 Microsoft Entra ID Workforce Identity Federation(WIF) SSO 400 인증 오류를 진단하는 `gemini-enterprise-governance-guard`의 CLI 옵션, 환경 변수, 기능 구현 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 토폴로지와 시퀀스 및 비기능 거버넌스 규약은 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (BR-*) | SDD (NFR-*) | TDD (FR-*) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` |
| **BR-02** (마켓플레이스 및 WIF SSO 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (3대 거버넌스 상태 정밀 진단) | `diagnose.py` |
| **BR-03** (가상 실행 스모크 테스트 지원) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` |
| **BR-04** (거버넌스 차단 명세 및 조치 가이드) | **NFR-04** (4대 표준 리소스 라벨링) | **FR-04** (직관적 콘솔 조치 가이드 및 복구 처방) | `diagnose.py`, `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-04** (4대 표준 리소스 라벨링) | **FR-05** (4대 필수 표준 라벨링 주입) | `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 API 호출 없이 가상 샘플 데이터로 거버넌스 및 WIF 진단 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project` | `str` | 자동 감지 | 대상 Google Cloud 프로젝트 ID |
| `--ge-app-id` | `str` | `GE_APP_ID` 또는 `default-enterprise-agent-app` | Gemini Enterprise App 인스턴스 ID |
| `--json` | `bool` (플래그) | `False` | 진단 결과를 JSON 포맷으로 표준 출력 |

### 실전 호출 예시

```bash
# 1. 특정 프로젝트와 GE App 인스턴스 대상 3대 거버넌스 실시간 감사
python diagnose.py --project my-gcp-project --ge-app-id prod-ge-app

# 2. 정기 보안 감사 파이프라인 연동용 JSON 포맷 출력
python diagnose.py --ge-app-id prod-ge-app --json

# 3. 외부 API 호출 없이 모의 데이터로 거버넌스 리포트 및 JSON 출력 검증
python diagnose.py --dry-run --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `GE_APP_ID` | Gemini Enterprise App 인스턴스 ID | `--ge-app-id` 미지정 시 참조, 최종 기본값 `default-enterprise-agent-app` |
| `WORKFORCE_POOL_ID` | Microsoft Entra ID 연동 Workforce Identity 풀 ID | 미지정 시 조직 내 Workforce Pools 실시간 조회 |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자(`--config`, `--dry-run`, `--ge-app-id`, `--json`, `--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 대상 리소스를 확정한다. |
| **FR-02** | **BR-02** | **3대 거버넌스 상태 정밀 진단** | Discovery Engine의 `allowMarketplaceAgents` 설정, 등록 스킬의 외부 웹훅 여부, Cloud IAM Workforce Pools의 OIDC/SAML 클레임 매핑을 교차 감사하여 `PASS`, `WARN`, `CRITICAL` 등급을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 API 호출을 우회하고 내장 모의 거버넌스 및 WIF 데이터로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04** | **직관적 콘솔 조치 가이드 및 복구 처방** | 마켓플레이스 차단 절차, 미승인 스킬 Suspend 안내, Entra ID WIF 속성 매핑 보완 `gcloud` 명령어를 터미널과 `report.md`에 출력한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 표준 라벨링 주입** | Workforce Identity 풀 공급업체 및 관련 리소스 구성 시 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-governance-guard`, `env=sample`, `created-by=customer-engineer`)을 반영한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 리포트 (`report.md`)**: 실행 시 현재 디렉터리에 자동 생성 및 덮어쓰기되며, 마켓플레이스 통제, 사내 스킬 거버넌스, Workforce Identity SSO 인증 3대 범주 판정표와 CLI 복구 처방을 포함한다.
- **검증 절차**:
  - `python diagnose.py --help`: 전체 5개 CLI 플래그와 도움말 출력 정상 확인
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 종료 코드 0 반환 및 가명(`sample-project-id`) 기반 `report.md` 생성 확인

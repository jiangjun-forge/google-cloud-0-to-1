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

# 기술 상세 설계서 (TDD): 서울 리전 Model Armor 기능 제약 및 한국형 가드레일 하이브리드 보완 진단기 (korea-model-armor-guard)

본 문서는 `korea-model-armor-guard` 도구의 요구 사항 추적성 매핑, CLI 호출 옵션 상세 명세, 환경 변수 계층형 폴백 규격, 기능적 기술 요구 사항(FR) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 런타임 토폴로지 및 비기능 거버넌스 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (현장 장애 및 리스크 사전 탐지) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`audit_model_armor_template`, `check_korea_infotypes`) |
| **BR-02** (표준화된 자동 진단 체계 구축) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_data`, `--dry-run`) |
| **BR-04** (실무자 조치 가이드 및 리포트 안내) | **NFR-04** (리포트 절대 경로 저장 보장) | **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리 안내) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (보안 규약 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 API 호출 없이 가상 샘플 데이터로 진단을 시뮬레이션한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 대상 GCP 프로젝트 ID (미지정 시 `gcloud` 활성 프로젝트 자동 감지). |
| `--json` | `bool` (`store_true`) | `False` | 진단 결과를 JSON 포맷으로 표준 출력한다. |
| `--location` | `str` | `LOCATION` 또는 `asia-northeast3` | 점검 대상 리전 (기본값: `asia-northeast3`). |
| `--template` | `str` | `TEMPLATE_ID` 또는 `None` | 특정 Model Armor 템플릿 ID (미지정 시 리전 내 전체 템플릿 점검). |

### 실전 호출 예시

```bash
# 1. 가상 모의 템플릿 데이터로 서울 리전 정합성 진단 시뮬레이션
python diagnose.py --dry-run

# 2. 특정 프로젝트의 서울 리전 Model Armor 템플릿 전수 점검
python diagnose.py --project my-prod-project --location asia-northeast3

# 3. 특정 템플릿 ID만 지정하여 CI/CD용 JSON 결과 추출
python diagnose.py --project my-prod-project --location asia-northeast3 --template ma-template-seoul-finance --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 점검 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `LOCATION` | Model Armor 및 SDP 템플릿 점검 리전 | `asia-northeast3` |
| `TEMPLATE_ID` | 단일 집중 점검 대상 Model Armor 템플릿 ID | 미지정 시 대상 리전 내 전체 템플릿 목록 자동 탐색 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값 (asia-northeast3)`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-02** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자(`--config`, `--dry-run`, `--json`, `--location`, `--project`, `--template`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트 및 대상 리소스를 자동 확정한다. |
| **FR-02** | **BR-01** | **핵심 운영 지표 및 설정 상태 정밀 진단** | 서울 리전(`asia-northeast3`) Model Armor 템플릿의 미지원 필터(프롬프트 인젝션, 악성 URL, RAI) 활성화 여부와 한국형 6대 민감 정보(InfoTypes) 포함 상태를 점검하여 `HEALTHY`, `WARN`, `CRITICAL` 등급을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04** | **직관적 콘솔 조치 가이드 및 리소스 정리 안내** | 진단 완료 시 복습 및 사내 공유용 리포트(`report.md`)를 자동 생성(덮어쓰기)하고, Google Cloud 콘솔 조치 URL(Bare URL 표준)과 하이브리드 가드레일 CLI 복구 명령어를 출력한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 라벨링 적용** | Model Armor 및 Sensitive Data Protection 리소스 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=korea-model-armor-guard`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 스크립트 디렉터리 절대 경로에 Model Armor 템플릿별 리전, 인포타입 수, 프롬프트 인젝션 설정, 심각도 판정 및 온소일 하이브리드 보완 처방을 담은 Markdown 리포트를 덮어쓰기 저장한다.
- **CLI 도움말 검증**: `python diagnose.py --help` 실행 시 6개 CLI 옵션과 설명이 오류 없이 출력되어야 한다.
- **가상 실행 스모크 검증**: `python diagnose.py --dry-run` 실행 시 종료 코드 `0`으로 완료되고 `report.md`가 생성되어야 한다.

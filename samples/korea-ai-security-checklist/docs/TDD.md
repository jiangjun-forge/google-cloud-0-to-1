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

# 기술 상세 설계서 (TDD): Gemini & Gemini Enterprise 도입을 위한 한국형 AI 보안성 심의 체크리스트 진단기 (korea-ai-security-checklist)

본 문서는 `korea-ai-security-checklist` 도구의 요구 사항 추적성 매핑, CLI 호출 옵션 상세 명세, 환경 변수 계층형 폴백 규격, 기능적 기술 요구 사항(FR) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 런타임 토폴로지 및 비기능 거버넌스 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (20대 핵심 보안 심의 카탈로그 표준화) | **NFR-03** (민감 정보 비식별화 및 보안 규약) | **FR-01** (20대 핵심 보안 체크리스트 카탈로그 내장) | `diagnose.py` (`CHECKLIST_ITEMS`), `docs/CHECKLIST.md` |
| **BR-02** (구글 공식 약관 및 인증 소명 결합) | **NFR-03** (Bare URL 원칙 준수) | **FR-02** (공식 정책 및 인증 소명 자동 결합) | `diagnose.py` (`load_catalog`) |
| **BR-03** (사내 GCP 인프라 기술 통제 실측 감사) | **NFR-01** (최소 IAM 권한 준수) | **FR-03** (실시간 GCP 리소스 보안 감사) | `diagnose.py` (`audit_live_infrastructure`) |
| **BR-04** (CISO 제출용 완제품 소명서 생성) | **NFR-02**, **NFR-04** (가상 실행 및 절대 경로 저장) | **FR-04** (CISO 제출용 완제품 소명서 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (보안 규약 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 GCP API 호출 없이 시뮬레이션 데이터로 완제품 보안성 소명 리포트를 즉시 생성한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 진단 대상 GCP 프로젝트 ID (미지정 시 `gcloud` 활성 프로젝트 자동 감지). |
| `--json` | `bool` (`store_true`) | `False` | 진단 결과를 JSON 형식으로 표준 출력한다. |
| `-r`, `--region` | `str` | `REGION` 또는 `asia-northeast3` | 점검 대상 리전 (기본값: `asia-northeast3`). |
| `-t`, `--target-service` | `str` (`choices`) | `TARGET_SERVICE` 또는 `all` | 점검 대상 서비스 범위 (`all`, `gemini-api`, `gemini-enterprise` 중 선택). |

### 실전 호출 예시

```bash
# 1. 가상 모의 데이터로 20대 보안 체크리스트 소명서(report.md) 즉시 생성
python diagnose.py --dry-run

# 2. 특정 프로젝트의 서울 리전 Gemini Enterprise 도입 심의 실측 감사
python diagnose.py --project my-prod-project --region asia-northeast3 --target-service gemini-enterprise

# 3. Gemini API 전용 심의 결과를 CI/CD 파이프라인용 JSON으로 출력
python diagnose.py -p my-prod-project -t gemini-api --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `REGION` | 기술 통제 점검 대상 인프라 리전 | `asia-northeast3` |
| `TARGET_SERVICE` | 심의 대상 서비스 범위 (`all`, `gemini-api`, `gemini-enterprise`) | `all` |
| `AUDIT_BUCKET` | 감사 로그 적재 및 보존 상태 확인용 Cloud Storage 버킷 이름 | 미지정 시 프로젝트 내 자동 탐지 또는 모의 값 적용 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값 (asia-northeast3)`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **20대 핵심 보안 체크리스트 카탈로그 내장** | AI 거버넌스(4문항), 데이터 주권(2문항), 암호화(2문항), 네트워크 및 접근 통제(3문항), 감사 로깅 및 보존(3문항), AI 안전 및 개인 정보(2문항), 공급망 및 라이프사이클(4문항) 등 총 20개 문항을 정규화한다. 상세 체크리스트 정의 및 법적 소명 매핑은 `docs/CHECKLIST.md`를 표준 단일 진실 공급원(SSOT)으로 삼는다. |
| **FR-02** | **BR-02** | **공식 정책 및 인증 소명 자동 결합** | ISO/IEC 42001, No-Training, No-Human-Review 등 기술적으로 직접 쿼리하기 어려운 정책적 항목에 대해 구글 공식 보안 약관(CDPA) URL과 공인 소명 문구를 자동으로 정합 매핑한다. |
| **FR-03** | **BR-03** | **실시간 GCP 리소스 보안 감사** | `gcloud resource-manager org-policies list` 명령 등을 통해 핵심 보안 조직 정책, 리전 엔드포인트 격리, Cloud KMS CMEK 및 Cloud Audit Logs 활성화 상태를 실시간 대조하여 `PASS`, `PARTIAL`, `WARN` 판정을 내린다. |
| **FR-04** | **BR-04** | **CISO 제출용 완제품 소명서 (`report.md`) 생성** | 터미널 출력과 함께 표 서식의 마크다운 소명서(`report.md`)를 자동 생성(덮어쓰기)하여 즉시 사내 결재 및 제출 증적으로 활용할 수 있도록 지원한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 라벨링 적용** | 보안 심의 통제 대상 리소스 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=korea-ai-security-checklist`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 스크립트 디렉터리 절대 경로에 20대 핵심 보안 체크리스트 조견표, 항목별 판정(`PASS`/`PARTIAL`/`WARN`), 공식 증적 URL 및 보완 권고 사항을 포함한 Markdown 소명서를 덮어쓰기 저장한다.
- **CLI 도움말 검증**: `python diagnose.py --help` 실행 시 모든 6개 CLI 옵션과 설명이 오류 없이 출력되어야 한다.
- **가상 실행 스모크 검증**: `python diagnose.py --dry-run` 실행 시 종료 코드 `0`으로 완료되고 `report.md`가 생성되어야 한다.

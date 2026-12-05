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

# 테스트 설계서 (TDD): Gemini & Gemini Enterprise 도입을 위한 한국형 AI 보안성 심의 체크리스트 진단기 (korea-ai-security-checklist)

본 문서는 `korea-ai-security-checklist`의 기능 요구 사항(`FR-01`~`FR-05`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 20대 핵심 보안 체크리스트 카탈로그(`FR-01`), 공식 약관/인증 소명 결합(`FR-02`), 실시간 GCP 리소스 보안 감사(`FR-03`), CISO 제출용 `report.md` 생성(`FR-04`), 4대 표준 라벨링(`FR-05`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 6개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: GCP API 호출 없이 20대 전 항목 완제품 소명서(`report.md`)와 `--json` 출력을 확인한다.
  - **서비스 범위 필터 및 실환경 읽기 전용 감사**: `-t gemini-api` / `-t gemini-enterprise` 분기 및 조직 정책/KMS/Audit Logs 읽기 전용 감사를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01** (20대 핵심 보안 체크리스트 카탈로그 내장) | **TC-02**, **TC-03** | `diagnose.py`, `docs/CHECKLIST.md` |
| **FR-02** (공식 정책 및 인증 소명 자동 결합) | **TC-02** | `diagnose.py`, `report.md` |
| **FR-03** (실시간 GCP 리소스 보안 감사) | **TC-04** | `diagnose.py` |
| **FR-04** (CISO 제출용 완제품 소명서 `report.md` 생성) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-05** (4대 필수 표준 라벨링 적용) | **TC-05** | `diagnose.py`, `README.md` |
| **NFR-01** (최소 IAM 권한 준수) | **TC-04** | `diagnose.py` |
| **NFR-02** (가상 실행 모드 `--dry-run`) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-02** | `diagnose.py`, `report.md` |
| **NFR-04** (리포트 절대 경로 저장 보장) | **TC-02** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 인터페이스 및 도움말 계약
- **실행 명령 및 사전 조건**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 6개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `--json`, `-r`/`--region`, `-t`/`--target-service`)가 누락 없이 출력된다.

### TC-02: 가상 실행 20대 보안 소명서 및 절대 경로 저장
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 이내 종료 코드 0 반환, `SEC-01`~`SEC-20` 판정(`PASS`/`PARTIAL`/`WARN`)과 CDPA/ISO 42001 Bare URL이 포함된 `report.md`를 생성한다.

### TC-03: 대상 서비스 필터 및 JSON 출력 검증
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run -t gemini-api --json`
- **기대 결과 (Pass 기준)**: 표준 출력으로 유효한 JSON 페이로드가 반환되며 `gemini-api` 필터 범위가 정확히 적용된다.

### TC-04: 실환경 조직 정책/KMS/Audit Logs 읽기 전용 감사
- **실행 명령 및 사전 조건**: `python diagnose.py -p <ID> -r asia-northeast3 -t all` (사전 조건: `organizationViewer`, `logging.viewer`, `cloudkms.viewer`)
- **기대 결과 (Pass 기준)**: 리소스를 변조하지 않고 읽기 전용으로 실측 보안 통제 상태를 평가한다.

### TC-05: 4대 표준 라벨링 준수 검증
- **실행 명령 및 사전 조건**: `report.md` 및 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=korea-ai-security-checklist`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 GCP API 호출 없이 시뮬레이션 데이터로 완제품 보안성 소명 리포트를 즉시 생성한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 진단 대상 GCP 프로젝트 ID (미지정 시 `gcloud` 활성 프로젝트 자동 감지). |
| `--json` | `bool` (`store_true`) | `False` | 진단 결과를 JSON 형식으로 표준 출력한다. |
| `-r`, `--region` | `str` | `REGION` 또는 `asia-northeast3` | 점검 대상 리전 (기본값: `asia-northeast3`). |
| `-t`, `--target-service` | `str` (`choices`) | `TARGET_SERVICE` 또는 `all` | 점검 대상 서비스 범위 (`all`, `gemini-api`, `gemini-enterprise` 중 선택). |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 모의 데이터로 20대 보안 체크리스트 소명서(report.md) 즉시 생성
python diagnose.py --dry-run

# 2. 특정 프로젝트의 서울 리전 Gemini Enterprise 도입 심의 실측 감사
python diagnose.py --project my-prod-project --region asia-northeast3 --target-service gemini-enterprise

# 3. Gemini API 전용 심의 결과를 CI/CD 파이프라인용 JSON으로 출력
python diagnose.py -p my-prod-project -t gemini-api --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **모의 데이터**: `--dry-run` 실행 시 내장 20대 체크리스트 모의 데이터와 가명 프로젝트 `sample-project-id`를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - `--json` 출력 파싱 오류 0건, `report.md` 내 실환경 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-04` 읽기 전용 감사 정상 동작 확인.

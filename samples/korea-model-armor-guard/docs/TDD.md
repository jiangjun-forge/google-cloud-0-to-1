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

# 테스트 설계서 (TDD): 서울 리전 Model Armor 기능 제약 및 한국형 가드레일 하이브리드 보완 진단기 (korea-model-armor-guard)

본 문서는 `korea-model-armor-guard`의 기능 요구 사항(`FR-01`~`FR-05`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 계층형 환경 설정 및 템플릿 자동 탐지(`FR-01`), 서울 리전 미지원 필터 및 한국형 6대 InfoTypes 점검(`FR-02`), 가상 실행 모드(`FR-03`), 하이브리드 가드레일 처방 및 `report.md` 절대 경로 저장(`FR-04`), 4대 표준 라벨링(`FR-05`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 6개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 API 호출 없이 3종 모의 템플릿(`CRITICAL`/`HEALTHY`) 판정과 `--json` 출력을 확인한다.
  - **실환경 읽기 전용 감사 검증**: `roles/modelarmor.viewer`, `roles/dlp.reader` 권한으로 서울 리전 템플릿을 조회한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 템플릿 자동 탐지) | **TC-01**, **TC-03** | `diagnose.py` |
| **FR-02** (서울 리전 미지원 필터 및 한국 6대 InfoTypes 진단) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-04** (하이브리드 처방 및 `report.md` 생성) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-05** (4대 필수 표준 라벨링 적용) | **TC-05** | `diagnose.py`, `README.md` |
| **NFR-01** (최소 IAM 권한 준수) | **TC-04** | `diagnose.py` |
| **NFR-02** (비대화형 환경 호환성) | **TC-02**, **TC-03** | `diagnose.py` |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-02** | `diagnose.py`, `report.md` |
| **NFR-04** (리포트 절대 경로 저장 보장) | **TC-02** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 인터페이스 및 도움말 계약
- **실행 명령 및 사전 조건**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 6개 CLI 플래그(`--dry-run`, `--config`, `--project`, `--json`, `--location`, `--template`)가 누락 없이 출력된다.

### TC-02: 가상 실행 3종 템플릿 판정 및 절대 경로 저장
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 이내 종료 코드 0 반환, `CRITICAL`/`HEALTHY` 등급 표와 온소일 하이브리드 처방이 포함된 `report.md`를 스크립트 디렉터리 절대 경로에 생성한다.

### TC-03: 템플릿 필터 및 JSON 출력 검증
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run --template ma-template-seoul-finance --json`
- **기대 결과 (Pass 기준)**: 표준 출력으로 유효한 JSON 페이로드가 반환되며 지정된 템플릿 필터가 반영된다.

### TC-04: 실환경 Model Armor/SDP 읽기 전용 감사
- **실행 명령 및 사전 조건**: `python diagnose.py --project <ID> --location asia-northeast3` (사전 조건: `modelarmor.viewer`, `dlp.reader`)
- **기대 결과 (Pass 기준)**: 템플릿을 변조하지 않고 읽기 전용으로 미지원 필터 및 한국 6대 InfoTypes를 진단한다.

### TC-05: 4대 표준 라벨링 준수 검증
- **실행 명령 및 사전 조건**: `report.md` 및 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=korea-model-armor-guard`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 API 호출 없이 가상 샘플 데이터로 진단을 시뮬레이션한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 대상 GCP 프로젝트 ID (미지정 시 `gcloud` 활성 프로젝트 자동 감지). |
| `--json` | `bool` (`store_true`) | `False` | 진단 결과를 JSON 포맷으로 표준 출력한다. |
| `--location` | `str` | `LOCATION` 또는 `asia-northeast3` | 점검 대상 리전 (기본값: `asia-northeast3`). |
| `--template` | `str` | `TEMPLATE_ID` 또는 `None` | 특정 Model Armor 템플릿 ID (미지정 시 리전 내 전체 템플릿 점검). |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 모의 템플릿 데이터로 서울 리전 정합성 진단 시뮬레이션
python diagnose.py --dry-run

# 2. 특정 프로젝트의 서울 리전 Model Armor 템플릿 전수 점검
python diagnose.py --project my-prod-project --location asia-northeast3

# 3. 특정 템플릿 ID만 지정하여 CI/CD용 JSON 결과 추출
python diagnose.py --project my-prod-project --location asia-northeast3 --template ma-template-seoul-finance --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **모의 데이터**: `--dry-run` 실행 시 3종 모의 Model Armor 템플릿과 가명 프로젝트 `sample-project-id`를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - `--json` 출력 파싱 오류 0건, `report.md` 내 실환경 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-04` 읽기 전용 감사 정상 동작 확인.

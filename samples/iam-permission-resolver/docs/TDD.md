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

# 기술 상세 설계서 (TDD): GCP IAM 권한 거부(403) 감사 역추적 및 원클릭 복구 (`iam-permission-resolver`)

본 문서는 `iam-permission-resolver`의 요구 사항 추적성, CLI 호출 옵션 상세, 환경 변수 폴백 규격 및 기능 구현 명세를 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md), 시스템 아키텍처와 비기능 규약은 [SDD](SDD.md)를 참조한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (현장 장애 및 리스크 사전 탐지) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`fetch_audit_denials`, `parse_denial_events`) |
| **BR-02** (표준화된 자동 진단 체계 구축) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_scenario`, `--dry-run`) |
| **BR-04** (실무자 조치 가이드 및 리포트 안내) | **NFR-04** (리포트 절대 경로 저장 보장) | **FR-04** (직관적 콘솔 조치 가이드 및 리포트 자동 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (보안 규약 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

실행 진입점: `python diagnose.py [OPTIONS]`

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (flag) | `False` | 실제 Cloud Logging 호출 없이 가상 권한 거부 시뮬레이션을 실행한다 |
| `--config` | `bool` (flag) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 자동 감지 | GCP 프로젝트 ID (미지정 시 `gcloud` 활성 프로젝트 자동 감지) |
| `-d`, `--days` | `int` | `7` (`DAYS`) | 조회 대상 최근 기간 일수 |
| `-l`, `--limit` | `int` | `5` (`LIMIT_COUNT`) | 조회 대상 실패 로그 최대 건수 |

### 실전 호출 예시

```bash
# 1. 가상 시뮬레이션 실행 (Cloud Logging 조회 없이 모의 403 실패 및 처방 확인)
python diagnose.py --dry-run

# 2. 특정 프로젝트의 최근 14일간 403 권한 거부 로그 최대 20건 조회
python diagnose.py --project sample-project-id --days 14 --limit 20

# 3. 단축 플래그로 최근 1일 긴급 권한 장애 역추적
python diagnose.py -p sample-project-id -d 1 -l 10

# 4. 대화형 환경 설정 저장 후 기본 실행
python diagnose.py --config && python diagnose.py
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 감사 로그 조회 대상 GCP 프로젝트 ID | 미지정 시 `gcloud config get-value project` 자동 감지 |
| `DAYS` | Cloud Logging 조회 최근 기간 (일) | `7` |
| `LIMIT_COUNT` | 역추적할 실패 로그 최대 출력 건수 | `5` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-02** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자(`--config`, `--days`, `--dry-run`, `--limit`, `--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트 및 조회 범위를 자동 확정한다. |
| **FR-02** | **BR-01** | **핵심 운영 지표 및 설정 상태 정밀 진단** | Cloud Logging 데이터 액세스 감사 로그(`protoPayload.status.code=7`)에서 실패 주체, 대상 서비스, 메서드 및 누락 권한을 추출해 최소 권한 IAM 역할을 매핑한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 Cloud Logging API 호출을 우회하고 내장된 3건의 모의 권한 거부 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04** | **직관적 콘솔 조치 가이드 및 리포트 자동 생성** | 진단 완료 시 `report.md`를 자동 생성(덮어쓰기)하고, Google Cloud IAM 콘솔 URL(Bare URL 표준)과 계정 유형별 `gcloud projects add-iam-policy-binding` 명령어를 출력한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 라벨링 적용** | 연계 리소스 및 정책 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=iam-permission-resolver`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 스크립트 디렉터리 절대 경로에 `report.md`를 자동 생성하며, 403 실패 주체, 대상 서비스 및 메서드, 추천 최소 권한 역할 및 실행 가능한 `gcloud` 바인딩 명령어를 포함한다.
- **스모크 검증**: `python diagnose.py --help`로 전체 옵션을 확인하고, `python diagnose.py --dry-run`이 외부 네트워크 호출 없이 정상 종료(`0`)되는지 검증한다.

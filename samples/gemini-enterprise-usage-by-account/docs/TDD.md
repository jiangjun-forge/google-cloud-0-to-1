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

# 기술 상세 설계서 (TDD): Gemini Enterprise 공식 프롬프트/응답 로깅 및 계정별 사용량 분석기 (gemini-enterprise-usage-by-account)

본 문서는 Gemini Enterprise app 공식 내장 프롬프트/응답 로깅 데이터를 BigQuery에서 집계하여 계정별 호출량, 토큰 소비량 및 평균 응답 지연 시간을 분석하는 `gemini-enterprise-usage-by-account`의 CLI 옵션, 환경 변수, 기능 구현 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 토폴로지와 시퀀스 및 비기능 거버넌스 규약은 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (BR-*) | SDD (NFR-*) | TDD (FR-*) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (공식 로깅 활성화) | **NFR-01** (순수 Python 단일 실행) | **FR-01** (공식 로깅 콘솔 안내) | `diagnose.py`, `README.md` |
| **BR-02** (계정별 토큰 집계) | **NFR-02** (최소 IAM 권한 준수) | **FR-02** (BigQuery 표준 집계 SQL) | `diagnose.py` |
| **BR-03** (가상 실행 검증) | **NFR-03** (사내 식별 정보 비식별화) | **FR-03** (결정론적 가상 실행 모드) | `diagnose.py` |
| **BR-04** (최소 권한 및 무중단) | **NFR-01**, **NFR-03** | **FR-04** (IAM 권한 진단 및 리포트) | `diagnose.py`, `report.md` |
| **BR-05** (표준 라벨링 적용) | **NFR-04** (4대 표준 리소스 라벨링) | **FR-05** (4대 필수 표준 라벨링 주입) | `diagnose.py`, `README.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 BigQuery 쿼리 없이 가상 분석 리포트 시뮬레이션 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 자동 감지 | Google Cloud 프로젝트 ID (미지정 시 활성 프로젝트 자동 감지) |
| `--dataset` | `str` | `BQ_DATASET_ID` 또는 `gemini_enterprise_logs` | BigQuery 대상 로그 데이터세트 ID |
| `-d`, `--days` | `int` | `DAYS` 또는 `7` | 조회 대상 최근 기간 일수 |

### 실전 호출 예시

```bash
# 1. 특정 프로젝트와 BigQuery 데이터셋에서 최근 30일 계정별 토큰 사용량 집계
python diagnose.py -p my-gcp-project --dataset gemini_enterprise_logs -d 30

# 2. 최근 7일 기본 데이터셋 빠른 조회
python diagnose.py -d 7

# 3. BigQuery 권한 없이 모의 집계 SQL 및 리포트 생성 검증
python diagnose.py --dry-run -d 14
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `-p`/`--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `BQ_DATASET_ID` | BigQuery 프롬프트/응답 로그 데이터세트 ID | `--dataset` 미지정 시 참조, 기본값 `gemini_enterprise_logs` |
| `LOG_SINK_NAME` | Cloud Logging 라우터 싱크 이름 (참고 및 설정 안내용) | 선택적 오버라이드 |
| `DAYS` | 분석 대상 최근 기간 일수 | `-d`/`--days` 미지정 시 참조, 기본값 `7` |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: Gemini Enterprise app 공식 내장 로깅 설정 안내
- Gemini Enterprise app 관리 콘솔(`Settings > Audit & Compliance`)에서 BigQuery 직접 내보내기를 활성화하는 절차를 문서 및 리포트에 안내한다.

### FR-02: BigQuery 공식 집계 SQL 생성 및 실행
- 사용자 계정(`user_email`), 요청 수, 입력 토큰, 출력 토큰, 총 토큰, 평균 지연 시간을 일자별 파티션 필터(`_TABLE_SUFFIX`)를 적용하여 1분 내에 산출하는 최적화된 SQL을 제공한다.

### FR-03: 결정론적 가상 실행(`--dry-run`) 스모크 테스트
- `--dry-run` 플래그 입력 시 실제 BigQuery 호출 없이 내장된 가상 데이터를 기반으로 전체 분석 테이블 및 SQL을 0.5초 이내에 출력한다.
- 가상 실행 시 사내 프로젝트 ID를 가명(`sample-project-id`)으로 마스킹한다.

### FR-04: 표준 마크다운 리포트 자동 생성 및 덮어쓰기
- 진단 실행 결과를 바탕으로 사내 공유 및 복습용 `report.md`를 표준 규격으로 자동 생성 및 갱신한다.

### FR-05: 사내 거버넌스 4대 필수 표준 라벨링 주입
- BigQuery 로그 데이터세트 및 클라우드 리소스 생성 시 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-usage-by-account`, `env=sample`, `created-by=customer-engineer`)을 반영한다.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 리포트 (`report.md`)**: 실행 시 현재 디렉터리에 자동 생성 및 덮어쓰기되며, 사용자별 호출 횟수, 입력/출력/총 토큰 소비량 순위표, 평균 지연 시간 및 집계 SQL을 포함한다.
- **검증 절차**:
  - `python diagnose.py --help`: 전체 5개 CLI 플래그와 도움말 출력 정상 확인
  - `python diagnose.py --dry-run`: 외부 BigQuery 호출 없이 종료 코드 0 반환 및 가명(`sample-project-id`) 기반 `report.md` 생성 확인

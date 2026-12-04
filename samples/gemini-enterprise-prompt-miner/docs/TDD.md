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

# 기술 상세 설계서 (TDD): Gemini Enterprise 프롬프트 마이너 (gemini-enterprise-prompt-miner)

본 문서는 Gemini Enterprise app의 BigQuery 감사 로그에서 사용자 질의를 수집하고, 인라인 PII 마스킹, 멀티 턴 세션 묶음 정제, BigQuery 내장 임베딩(`ML.GENERATE_EMBEDDING`) 및 Auto-K K-Means++ 군집화를 통해 3R 마이크로 업무를 발굴하는 `gemini-enterprise-prompt-miner`의 CLI 옵션, 환경 변수, 기능 구현 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 토폴로지와 시퀀스 및 비기능 거버넌스 규약은 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (BR-*) | SDD (NFR-*) | TDD (FR-*) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (프롬프트 로그 수집 및 멀티 턴 세션 묶음) | **NFR-01** (순수 Python 단일 실행) | **FR-01** (`cloudaudit_googleapis_com_data_access` 세션 병합 쿼리) | `diagnose.py` |
| **BR-02** (인라인 PII 마스킹 및 임직원 비식별화) | **NFR-02** (인라인 PII 보호 및 가명화) | **FR-02** (6대 PII 정규식 살균 및 `emp-xxxx` 솔트 해시) | `diagnose.py` |
| **BR-03** (BigQuery 단일 내장 임베딩 파이프라인) | **NFR-01**, **NFR-03** | **FR-03** (`ML.GENERATE_EMBEDDING` + `gemini-embedding-001`) | `diagnose.py` |
| **BR-04** (자율 적응형 Auto-K 마이크로 업무 군집화) | **NFR-03** (결정론적 가상 실행 및 폴백) | **FR-04** (Auto-K 결정식 및 K-Means++ 코사인 군집화) | `diagnose.py` |
| **BR-05** (3R 기반 에이전트 및 도구 전환 대시보드) | **NFR-04** (4대 표준 리소스 라벨링) | **FR-05** (자산 유형 매핑 및 `report.md` 생성) | `diagnose.py`, `report.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 모의 질의 데이터(60건, 24개 세션)로 가상 분석 실행 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project` | `str` | `""` (자동 감지) | BigQuery 감사 로그 및 내장 임베딩 연동용 GCP 프로젝트 ID |
| `--clusters` | `str` | `auto` | 도출할 업무 군집 수 K (`auto` 모수 기반 자율 계산 또는 정수 지정) |
| `--dataset` | `str` | `gemini_logging` | BigQuery 프롬프트 감사 로그 데이터세트 ID |
| `--days` | `int` | `30` | 분석 대상 최근 기간 일수 |
| `--input` | `str` | `""` | 로컬 JSONL 파일 경로 (생략 시 BigQuery 또는 모의 데이터 사용) |
| `--location` | `str` | `asia-northeast3` | BigQuery 데이터세트 리전 |
| `--model` | `str` | `gemini_embedding_001` | BigQuery 내장 원격 임베딩 모델 이름 |
| `--no-group-sessions` | `bool` (플래그) | `False` | 멀티 턴 대화 묶음 처리 비활성화 및 단일 질의 단위 분석 |
| `--no-pii-masking` | `bool` (플래그) | `False` | 프라이버시 인라인 PII 마스킹 비활성화 |
| `--output` | `str` | `report.md` | 출력 보고서 마크다운 파일명 |

### 실전 호출 예시

```bash
# 1. 최근 14일 BigQuery 감사 로그에서 Auto-K로 3R 마이크로 업무 발굴
python diagnose.py --project my-gcp-project --dataset gemini_logging --days 14 --clusters auto

# 2. 로컬 JSONL 프롬프트 로그 파일을 15개 군집으로 지정 분석하여 별도 파일 저장
python diagnose.py --input ./prompts.jsonl --clusters 15 --output custom_report.md

# 3. 멀티 턴 묶음 없이 단일 질의 단위로 모의 분석 테스트
python diagnose.py --dry-run --no-group-sessions --clusters 10
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `LOCATION` | BigQuery 데이터세트 리전 | `--location` 미지정 시 참조, 기본값 `asia-northeast3` |
| `BQ_DATASET_ID` | BigQuery 프롬프트 감사 로그 데이터세트 ID | `--dataset` 미지정 시 참조, 기본값 `gemini_logging` |
| `CLUSTERS` | 업무 군집 수 K (`auto` 또는 숫자) | `--clusters` 미지정 시 참조, 기본값 `auto` |
| `DAYS` | 분석 대상 최근 기간 일수 | `--days` 미지정 시 참조, 기본값 `30` |
| `ENABLE_PII_MASKING` | 인라인 PII 마스킹 활성화 여부 | `--no-pii-masking` 미지정 시 기본 활성화 (`true`) |
| `GROUP_MULTI_TURN` | 멀티 턴 세션 묶음 활성화 여부 | `--no-group-sessions` 미지정 시 기본 활성화 (`true`) |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: BigQuery 감사 로그 수집 및 멀티 턴 세션 묶음 쿼리
- 대상 테이블: `<PROJECT_ID>.<DATASET>.cloudaudit_googleapis_com_data_access`
- `session_id` 기준으로 최근 `DAYS` 기간의 Discovery Engine 질의를 시간순 병합한다:
  ```sql
  SELECT
    JSON_EXTRACT_SCALAR(protopayload_auditlog.requestJson, '$.query') AS query,
    protopayload_auditlog.authenticationInfo.principalEmail AS user_email,
    COALESCE(
      JSON_EXTRACT_SCALAR(protopayload_auditlog.requestJson, '$.conversation'),
      JSON_EXTRACT_SCALAR(protopayload_auditlog.requestJson, '$.sessionId'),
      protopayload_auditlog.authenticationInfo.principalEmail
    ) AS session_id,
    timestamp
  FROM `<PROJECT_ID>.<DATASET>.cloudaudit_googleapis_com_data_access`
  WHERE protopayload_auditlog.serviceName = 'discoveryengine.googleapis.com'
    AND JSON_EXTRACT_SCALAR(protopayload_auditlog.requestJson, '$.query') IS NOT NULL
    AND timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
  ORDER BY session_id, timestamp ASC
  ```

### FR-02: 인라인 PII 마스킹 및 임직원 비식별화
- 주민등록번호, 계좌번호, 휴대전화번호, 이메일, 신용카드, IP 주소를 전처리 단계에서 정규식 살균한다.
- 사용자 계정을 SHA-256 솔트 해시 기반 가명(`emp-xxxx`)으로 치환한다.

### FR-03: BigQuery 단일 내장 임베딩 파이프라인
- `ML.GENERATE_EMBEDDING` SQL 함수와 BigQuery 원격 모델(`gemini-embedding-001`)을 호출한다.
- 태스크 타입 및 차원: `STRUCT('CLUSTERING' AS task_type, 512 AS output_dimensionality)`.

### FR-04: 자율 적응형 Auto-K 및 K-Means++ 코사인 군집화
- 입력 대화 세션 모수에 따라 상투적 5대 대분류를 탈피하여 10~30개 이상의 마이크로 업무 군집으로 동적 분할한다.
- K-Means++ 초기화, 정규화 코사인 거리($1.0 - \text{cosine\_similarity}$), 최대 35회 반복 수렴 조건을 적용한다.

### FR-05: 3R 기반 자산 유형 매핑 및 `report.md` 생성
- 각 군집의 반복성, 규칙성, 검색 집약성을 평가하여 `API 연동 도구 (Tool)`, `지식 검색 에이전트 (RAG Agent)`, `자율 복구 에이전트 (Autonomous Agent)` 3대 자산 명세와 추천 시스템 지침 초안을 `report.md`로 생성한다.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 리포트 (`report.md`)**: 실행 시 지정된 출력 경로(기본 `report.md`)에 자동 생성되며, PII 마스킹 통계, Auto-K 군집 랭킹표, 자산 유형별 전환 대시보드, 추천 시스템 지침 초안을 포함한다.
- **검증 절차**:
  - `python diagnose.py --help`: 전체 12개 CLI 플래그와 도움말 출력 정상 확인
  - `python diagnose.py --dry-run`: 외부 BigQuery 호출 없이 종료 코드 0 반환 및 모의 세션 기반 `report.md` 생성 확인

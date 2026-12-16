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

# 테스트 설계서 (TDD): 엔터프라이즈 AI 앱 생애 주기 및 콜드라인 냉동 거버넌스 진단기

본 문서는 `app-lifecycle-manager`의 기능 요구 사항(`FR-01`~`FR-12`) 및 비기능 요구 사항(`NFR-01`~`NFR-06`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-12`, `TC-NFR-01`~`TC-NFR-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-12`)은 `TC-01`~`TC-12`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-06`)은 `TC-NFR-01`~`TC-NFR-06`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **5단계 결정론적 가상 실행 검증 (`--dry-run`)**: 내장 7개 사내 앱 인벤토리로 시맨틱 중복 게이트, Aspect 등록, Hit/TTL 코호트 분류, GQL 블라스트 반경 분석, 업스트림/NHI 차단, Coldline 타임캡슐, `rehydrate.sh`, 자연어 복원 검색, 프로덕션 승격 및 영수증 출력을 각각 독립 단언한다.
- **보안 및 블라스트 반경 가드 검증**: 평문 시크릿 4건 마스킹(`<REDACTED_SECRET_MANAGER_REF>`), 미차단 활성 호출자 거부(`ValueError`), 리전/모델 표준 및 비식별화 원칙을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC`) | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (코사인 유사도 기반 사전 빌드 중복 차단 게이트) | **TC-01** | `--check-duplicate` 자연어 질의 기반 코사인 유사도 매칭 및 재사용/복원 판정 검증 |
| **FR-02** (Knowledge Catalog 커스텀 엔트리 및 Aspect 등록) | **TC-02** | `one-time-ai-app` 엔트리 및 `app-lifecycle-governance` Aspect 페이로드 합성 검증 |
| **FR-03** (Hit-Count 및 TTL 기반 4대 코호트 분류 엔진) | **TC-03** | 냉동 4건, 승격 1건, 기 냉동 1건, 활성 유지 1건 4대 코호트 분류 검증 |
| **FR-04** (BigQuery Property Graph DDL 및 GQL 쿼리 생성) | **TC-04** | `CREATE OR REPLACE PROPERTY GRAPH` DDL 및 멀티홉 `GQL` 쿼리 생성 검증 |
| **FR-05** (업스트림 트리거 차단 및 트래픽 0% 전환 명령 합성) | **TC-05** | 업스트림 호출자 5건 차단 및 `--to-zero` 트래픽 드레이닝 명령 생성 검증 |
| **FR-06** (만료 앱 NHI 서비스 계정 IAM 권한 회수 명령 합성) | **TC-06** | 만료 앱 다운스트림 비인간 서비스 계정(NHI) IAM 바인딩 회수 명령 검증 |
| **FR-07** (시크릿 살균 및 Coldline 타임캡슐 매니페스트 생성) | **TC-07** | 평문 시크릿 살균(`<REDACTED_SECRET_MANAGER_REF>`) 및 Coldline 캡슐 매니페스트 검증 |
| **FR-08** (60초 원상 복구 부활 스크립트 `rehydrate.sh` 생성) | **TC-08** | 원클릭 재배포 및 최소 권한 복원 `rehydrate.sh` 스크립트 생성 검증 |
| **FR-09** (`CRYO_ARCHIVED` 대상 Search-to-Restore 검색) | **TC-09** | `--restore-query` 자연어 검색 순위 및 부활 실행 명령어 반환 검증 |
| **FR-10** (Cloud Build 승격 패키지 및 5대 보안 하드닝 명세) | **TC-10** | 상위 4% 앱 Cloud Build 파이프라인, 5대 보안 체크리스트 및 `GRADUATED` 전이 검증 |
| **FR-11** (순 절감액 산출 및 `report.md` 영수증 자동 생성) | **TC-11** | Coldline 보관료 차감 순 절감액 및 `report.md` 자동 생성(덮어쓰기) 검증 |
| **FR-12** (모든 생성 리소스 및 가이드 내 4대 표준 라벨 주입) | **TC-12** | 4대 표준 라벨 플래그 누락 없음 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC`) | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (무과금 결정론적 가상 실행 `--dry-run`) | **TC-NFR-01** | GCP 인증 없이 5초 이내 종료 코드 `0` 및 `--help` 옵션 출력 검증 |
| **NFR-02** (시크릿 제로 유출 Zero Secret Leakage) | **TC-NFR-02** | 출력 및 `report.md` 내 평문 API 키, 비밀번호, 베어러 토큰 0건 검증 |
| **NFR-03** (블라스트 반경 안전 게이트 Blast-Radius Gate) | **TC-NFR-03** | 미차단 활성 호출자(`safe_to_dispose=False`) 감지 시 아카이빙 `ValueError` 거부 검증 |
| **NFR-04** (일반 GCP 인프라 서울 리전 기본 배치) | **TC-NFR-04** | 일반 클라우드 리소스 가이드의 `asia-northeast3` 기본 리전 적용 검증 |
| **NFR-05** (Gemini 글로벌 리전 및 실행 모델 ID 준수) | **TC-NFR-05** | `global` 추론 리전 및 `gemini-4-hydrogen`/`gemini-embedding-001` ID 반영 검증 |
| **NFR-06** (실환경 프로젝트 ID 및 PII 비식별화) | **TC-NFR-06** | `sample-project-id` 가명 일관 적용 및 실환경 프로젝트 ID, PII 0건 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 사전 빌드 시맨틱 중복 차단 게이트 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --check-duplicate "사내 휴가 규정 Q&A 챗봇"`
- **기대 결과 (Pass 기준)**: 입력 자연어 질의에 대한 코사인 유사도 순위와 `REUSE_ACTIVE` 또는 `REHYDRATE_CRYO` 판정이 정상 출력된다.

### TC-02: Knowledge Catalog 거버넌스 Aspect 등록 페이로드 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 커스텀 엔트리(`one-time-ai-app`) 및 `app-lifecycle-governance` Aspect 페이로드(상태, 호출 수, TTL, 냉동 URI)가 출력된다.

### TC-03: Hit-Count 및 TTL 기반 4대 코호트 분류 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 7개 내장 앱 인벤토리가 `CRYO_DISPOSAL`(4건), `PRODUCTION_GRADUATION`(1건), `ALREADY_ARCHIVED`(1건), `KEEP_ACTIVE`(1건)으로 정확히 분류된다.

### TC-04: BigQuery Property Graph DDL 및 GQL 멀티홉 쿼리 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 리니지 섹션 검사
- **기대 결과 (Pass 기준)**: `CREATE OR REPLACE PROPERTY GRAPH` DDL과 `GRAPH ... MATCH` 멀티홉 GQL 쿼리가 정상 출력된다.

### TC-05: 업스트림 호출자 차단 및 트래픽 드레이닝 명령 검증
- **검증 대상**: `FR-05`
- **사전 조건**: **TC-04** 선행 완료
- **실행 명령**: `report.md` 업스트림 차단 섹션 검사
- **기대 결과 (Pass 기준)**: 식별된 업스트림 트리거 5건(`Cloud Scheduler`, `Eventarc`, `Pub/Sub`, `Workflows`, `A2A`) 차단 및 `--to-zero` 명령어가 빠짐없이 포함된다.

### TC-06: 만료 앱 NHI 서비스 계정 IAM 권한 회수 명령 검증
- **검증 대상**: `FR-06`
- **사전 조건**: **TC-04** 선행 완료
- **실행 명령**: `report.md` NHI 회수 섹션 검사
- **기대 결과 (Pass 기준)**: 만료 앱 다운스트림 비인간 서비스 계정(NHI) 5건의 `remove-iam-policy-binding` 및 비활성화 명령어가 포함된다.

### TC-07: 시크릿 살균 및 Coldline 타임캡슐 매니페스트 검증
- **검증 대상**: `FR-07`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 타임캡슐 섹션 검사
- **기대 결과 (Pass 기준)**: 민감 환경 변수가 `<REDACTED_SECRET_MANAGER_REF>`로 치환된 Coldline 캡슐 매니페스트와 아카이브 URI(`gs://sample-project-id-onetime-archive/...`)가 생성된다.

### TC-08: 60초 원상 복구 부활 스크립트 `rehydrate.sh` 생성 검증
- **검증 대상**: `FR-08`
- **사전 조건**: **TC-07** 선행 완료
- **실행 명령**: `report.md` 복구 스크립트 섹션 검사
- **기대 결과 (Pass 기준)**: 컨테이너 재배포 및 최소 권한 복원을 수행하는 `rehydrate.sh` 스크립트 내용과 원클릭 실행 명령어가 포함된다.

### TC-09: 냉동 타임캡슐 자연어 시맨틱 복원 검색 검증
- **검증 대상**: `FR-09`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --restore-query "법인세 판례 검색"`
- **기대 결과 (Pass 기준)**: `CRYO_ARCHIVED` 앱 대상 코사인 유사도 순위와 `gcloud storage cat .../rehydrate.sh | bash` 부활 명령어가 반환된다.

### TC-10: 상위 4% 앱 프로덕션 승격 패키지 및 보안 하드닝 검증
- **검증 대상**: `FR-10`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 승격 섹션 검사
- **기대 결과 (Pass 기준)**: 상위 4% 앱 대상 Cloud Build 배포 명세, 5대 보안 하드닝 체크리스트 및 `GRADUATED` 전이 절차가 포함된다.

### TC-11: FinOps 순 절감액 산출 및 `report.md` 자동 생성 검증
- **검증 대상**: `FR-11`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 파일 확인
- **기대 결과 (Pass 기준)**: Coldline 보관료 차감 월간/연간 순 절감액과 회수 지표가 담긴 `report.md`가 자동 생성(덮어쓰기)된다.

### TC-12: 사내 거버넌스 4대 표준 라벨링 주입 검증
- **검증 대상**: `FR-12`
- **사전 조건**: **TC-11** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=app-lifecycle-manager`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 온전히 포함된다.

### TC-NFR-01: 무과금 결정론적 가상 실행 및 CLI 계약 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: Python 3 실행 환경, GCP 인증 불필요
- **실행 명령**: `python diagnose.py --help` 및 `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `--help`로 6개 옵션이 출력되며 `--dry-run`이 외부 API 호출 없이 5초 이내에 종료 코드 `0`으로 완주한다.

### TC-NFR-02: 평문 시크릿 제로 유출 감사 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: **TC-11** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 대상 시크릿 패턴 감사
- **기대 결과 (Pass 기준)**: 평문 API 키, 비밀번호, 베어러 토큰 잔존 건수가 0건이며 민감 값은 `<REDACTED_SECRET_MANAGER_REF>`로 마스킹된다.

### TC-NFR-03: 블라스트 반경 안전 게이트 차단 동작 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `CryoArchiver.create_cryo_capsule` 호출 시 `safe_to_dispose=False` 조건 검증
- **기대 결과 (Pass 기준)**: 미차단 활성 호출자가 존재할 때 `ValueError`를 발생시켜 냉동 아카이빙 진행을 차단한다.

### TC-NFR-04: 일반 GCP 인프라 서울 리전 기본 배치 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --region asia-northeast3`
- **기대 결과 (Pass 기준)**: Cloud Run, BigQuery, Cloud Storage, Knowledge Catalog 리소스 가이드가 모두 `asia-northeast3` 리전으로 출력된다.

### TC-NFR-05: Gemini 글로벌 리전 및 실행 모델 ID 준수 검증
- **검증 대상**: `NFR-05`
- **사전 조건**: **TC-11** 선행 완료
- **실행 명령**: `report.md` 및 환경 설정 출력 감사
- **기대 결과 (Pass 기준)**: Gemini 추론 리전이 `global`로 고정되고 유효 실행 모델 ID(`gemini-4-hydrogen`, `gemini-embedding-001`)가 반영된다.

### TC-NFR-06: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-06`
- **사전 조건**: **TC-11** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명이 유지되며 실환경 프로젝트 ID 및 개인 식별 정보(PII)가 0건임을 확인한다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | GCP 과금이나 리소스 변경 없이 내장된 7개 사내 앱 인벤토리로 5단계 거버넌스를 가상 실행한다. |
| `--config` | `bool` (플래그) | `False` | 대화형 환경 설정 마법사를 실행하여 `.env` 파일을 생성한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 진단 대상 Google Cloud 프로젝트 ID를 지정한다. |
| `--check-duplicate` | `str` | `'재무팀 법인세 예규 및 조세심판원 판례 검색 웹앱'` | 1단계 개발 착수 전 시맨틱 중복 생성 방지 게이트에 사용할 자연어 앱 아이디어를 지정한다. |
| `--region` | `str` | `asia-northeast3` | 대상 인프라 리전을 지정한다. |
| `--restore-query` | `str` | `'조세심판원 법인세 판례 검색 웹앱'` | 5단계 자연어 시맨틱 복원 검색(Search-to-Restore)에 사용할 질의문을 지정한다. |

### 테스트 조합 호출 예시

```bash
# 1. 커스텀 중복 검사 및 복원 검색 질의 검증
python diagnose.py --dry-run --check-duplicate "사내 휴가 규정 Q&A 챗봇" --restore-query "법인세 판례 검색"

# 2. 특정 프로젝트 및 서울 리전 대상 실시간 진단 검증
python diagnose.py -p my-prod-project --region asia-northeast3
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 내장 7개 엔터프라이즈 앱 인벤토리 및 멀티홉 리니지 시드 데이터(`sample-project-id`)를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-12** 및 **TC-NFR-01**~**TC-NFR-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 평문 시크릿, PII, 실환경 프로젝트 ID 0건 확인.
  3. 4대 표준 라벨(`managed-by=google-cloud-0-to-1,scenario=app-lifecycle-manager,env=sample,created-by=customer-engineer`) 누락 없음.

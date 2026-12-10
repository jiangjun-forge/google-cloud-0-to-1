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

# 테스트 설계서 (TDD): Gemini Enterprise 사내 스킬 벌크 팩토리 (`gemini-enterprise-factory-skill`)

본 문서는 `gemini-enterprise-factory-skill`의 기능 요구 사항(`FR-01`~`FR-09`) 및 비기능 요구 사항(`NFR-01`~`NFR-05`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-09`, `TC-NFR-01`~`TC-NFR-05`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 20개 CLI 옵션(`--source`, `--count`, `--repo-url`, `--topic`, `--input-path`, `--private`, `--cleanup-batch` 등) 파싱 정합성을 검증한다.
- **4대 소스 벌크 합성 가상 실행 검증 (`--dry-run`)**: 외부 API 호출 없이 `logs`, `docs`, `web`, `github-skills` 소스별 N개 `SKILL.md` 컴파일, 사전 슬러그 중복 제거, `ALL_USERS` 기본 노출 및 `--private` 분기를 검증한다.
- **보안, SSRF, PII, 라벨링 검증**: `--repo-url` HTTPS/사설 IP 차단, 양방향 PII 마스킹, 4대 표준 라벨, `sample-project-id` 가명화 및 2.0초 타임아웃 폴백을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (`--source`, `--count`, `github-skills` 벌크 오케스트레이션) | **TC-01** | `--source=github-skills` 및 `--count 5` 벌크 합성 확인 |
| **FR-02** (BigQuery 감사 로그 PII 마스킹 및 Top-N 추출) | **TC-02** | `--source=logs` PII 마스킹 및 반복 업무 Top-N 확인 |
| **FR-03** (사내 문서, OpenAPI, CSV 청킹 및 분해 합성) | **TC-03** | `--source=docs --input-path` 독립 스킬 분해 확인 |
| **FR-04** (Google Search Grounding 업종별 N개 합성) | **TC-04** | `--source=web --topic` 최신 표준 스킬 N개 합성 확인 |
| **FR-05** (`ALL_USERS` 기본 등록, `--private`, `--cleanup-batch`) | **TC-05** | 기본 `ALL_USERS`, `--private` 및 `--cleanup-batch` 확인 |
| **FR-06** (`SKILL.md` 프론트매터, 가드레일 및 JSON 페이로드 조립) | **TC-06** | `SKILL.md` 무학습/PII 가드레일 및 `skillAgentDefinition` 확인 |
| **FR-07** (Cloud Storage 아티팩트 4대 표준 라벨 및 `batch-id` 주입) | **TC-07** | 아티팩트 및 `report.md` 4대 표준 라벨과 `batch-id` 확인 |
| **FR-08** (`/r/skills` 선조회 및 3계층 슬러그 중복 스킵) | **TC-08** | 3계층 케밥 케이스 슬러그 및 기등록 중복 스킵 확인 |
| **FR-09** (2.0초 타임아웃 및 결정론적 폴백 시드) | **TC-09** | 오프라인 폴백 및 `report.md` 중단 없는 생성 확인 |
| **NFR-01** (순수 Python 단일 실행 및 비대화형 호환) | **TC-NFR-01** | `--help` 20개 옵션 출력 및 빈 파이프 무정지 종료 확인 |
| **NFR-02** (양방향 PII 비식별화) | **TC-NFR-02** | `report.md` 내 실환경 PII 및 원문 계정 0건 확인 |
| **NFR-03** (결정론적 가상 실행 보장) | **TC-NFR-03** | `--dry-run` `sample-project-id` 가명화 및 미변경 확인 |
| **NFR-04** (외부 호출 소켓 타임아웃 방어) | **TC-NFR-04** | 2.0초~10.0초 타임아웃 내 프로세스 무정지 확인 |
| **NFR-05** (기본 모델 및 리전 규약 준수) | **TC-NFR-05** | `gemini-4-hydrogen`, `global`, `asia-northeast3` 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: Zero-Catalog 다중 소스 및 공개 `github-skills` 벌크 합성 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --source github-skills --repo-url https://github.com/google/skills --count 5`
- **기대 결과 (Pass 기준)**: 정적 카탈로그 없이 공개 스킬 저장소에서 지정 수량(5건) 스킬 임포트 및 변환 시뮬레이션 통과

### TC-02: 실시간 GE App 사용 로그 기반 Top-N 추출 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --source logs --count 5`
- **기대 결과 (Pass 기준)**: 모의 BigQuery 감사 로그에서 인라인 PII 마스킹 후 반복 업무 패턴 Top-5 스킬 추출 확인

### TC-03: 사내 제공 소스 문서 기반 스킬 분해 합성 검증
- **검증 대상**: `FR-03`
- **사전 조건**: 로컬 문서(`./README.md`) 존재
- **실행 명령**: `python diagnose.py --dry-run --source docs --input-path ./README.md --count 3`
- **기대 결과 (Pass 기준)**: 입력 문서를 청킹 분석하여 독립 실행 가능한 스킬 3건으로 분해 합성 확인

### TC-04: 실시간 웹 검색 기반 업종별 즉석 벌크 합성 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --source web --topic "제조업 구매 및 품질 설비 점검" --count 5`
- **기대 결과 (Pass 기준)**: 지정 주제 기반 최신 표준 업무 스킬 5건 및 `skillAgentDefinition` 합성 확인

### TC-05: 기본 전사 노출(`ALL_USERS`), `--private` 및 배치 일괄 회수 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --source web --topic "설비 점검" --count 2 --private && python diagnose.py --dry-run --cleanup-batch bulk-20261204-093000`
- **기대 결과 (Pass 기준)**: `--private` 지정 시 `PRIVATE` 초안 분기 및 `--cleanup-batch` 일괄 회수 시뮬레이션 정상 수행

### TC-06: 표준 `SKILL.md` 컴파일 및 `skillAgentDefinition` 조립 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: YAML 프론트매터, 무학습(No-Training), PII 보호, 환각 방지 가드레일 및 `skillAgentDefinition` 페이로드 포함 확인

### TC-07: Cloud Storage 아티팩트 4대 표준 라벨 및 `batch-id` 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-skill`, `env=sample`, `created-by=customer-engineer` 및 `batch-id` 포함 확인

### TC-08: 사전 슬러그/ID 중복 제거 게이트 검증
- **검증 대상**: `FR-08`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --source web --topic "제조업 구매" --count 5`
- **기대 결과 (Pass 기준)**: 모든 후보가 3계층 소문자 케밥 케이스 슬러그 규격을 준수하며 `/r/skills` 기등록 중복 후보 자동 스킵 확인

### TC-09: 폐쇄망 및 오프라인 2.0초 타임아웃 폴백 검증
- **검증 대상**: `FR-09`
- **사전 조건**: 오프라인 또는 가상 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 연결 없이 결정론적 폴백 시드로 `report.md` 정상 생성 및 종료 코드 `0` 반환

### TC-NFR-01: 순수 Python 단일 실행 및 비대화형 파이프 방어 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: Python 3 실행 환경 및 비대화형 표준 입력
- **실행 명령**: `python diagnose.py --help && echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 20개 CLI 옵션 정상 출력 및 입력 대기(Hang) 없이 종료 코드 `0` 반환

### TC-NFR-02: 양방향 PII 비식별화 감사 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: **TC-09** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: 개인 식별 정보 원문 및 실환경 계정 0건 확인

### TC-NFR-03: 결정론적 가상 실행 및 가명화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `sample-project-id`, `sample-ge-app-id` 가명 유지 및 실제 클라우드 스킬 미변경 확인

### TC-NFR-04: 외부 호출 소켓 타임아웃 방어 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: 오프라인 또는 가상 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 2.0초~10.0초 타임아웃 정책 준수로 프로세스 멈춤 없이 신속 종료

### TC-NFR-05: 기본 모델 및 리전 규약 준수 검증
- **검증 대상**: `NFR-05`
- **사전 조건**: `LOCATION` 환경 변수 미설정 상태
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `gemini-4-hydrogen` 모델, `global` Discovery Engine 리전, `asia-northeast3` 일반 인프라 리전 표준 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 배포 없이 가상 실행 검증 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project` | `str` | 자동 감지 | Google Cloud 프로젝트 ID (미지정 시 자동 감지) |
| `--bq-table` | `str` | `BQ_LOG_TABLE` 또는 `""` | `--source=logs`용 BigQuery 감사 로그 테이블 |
| `--catalog` | `str` | `./catalog.yaml` | 선언적 스킬 레시피 카탈로그 경로 또는 URL |
| `--chip` | `int` | `None` | 도구 칩 번호 직접 지정 (1~25) |
| `--cleanup-batch` | `str` | `""` | 지정된 `batch-id` 스킬 배치 일괄 회수 |
| `--count` | `int` | `5` | 벌크 합성 수량 (1~50) |
| `--deploy-engine` | `bool` (플래그) | `False` | Agent Engine 프로비저닝 (기본 실행과 동일) |
| `--ge-app-id` | `str` | 자동 감지 | Gemini Enterprise App 인스턴스 ID |
| `--input-path` | `str` | `""` | `--source=docs`용 사내 문서/OpenAPI 파일 또는 폴더 경로 |
| `--interactive` | `bool` (플래그) | `False` | 로컬 대화형 번호 선택기 가동 |
| `--location` | `str` | `global` | Discovery Engine 및 Gemini Enterprise app 리전 |
| `--private` | `bool` (플래그) | `False` | 기본 전사 노출(`ALL_USERS`) 대신 비공개 초안(`PRIVATE`)으로 등록 |
| `--prompt` | `str` | `None` | 사용자 직접 정의 연동 시스템 요구 사항 |
| `--repo-url` | `str` | `https://github.com/google/skills` | `--source=github-skills`용 공개 GitHub 스킬 저장소 URL |
| `--scaffold` | `bool` (플래그) | `False` | 로컬 단일 도구/스킬 매니페스트 합성 보조 모드 |
| `--skill-sa` | `str` | 자동 감지 | 스킬 실행 대행 서비스 계정 이메일 |
| `--source` | `str` (`logs`, `docs`, `web`, `github-skills`) | `None` | Zero-Catalog 벌크 합성 소스 |
| `--topic` | `str` | `""` | `--source=web`용 업종 또는 업무 도메인 주제 |

### 테스트 조합 호출 예시

```bash
# 1. 실시간 웹 검색 기반으로 제조업 표준 업무 스킬 10개 벌크 합성 및 /r/skills 등록
python diagnose.py --source web --topic "제조업 구매 및 품질 설비 점검" --count 10

# 2. 공개 GitHub 스킬 저장소에서 스킬 임포트 후 비공개 초안(PRIVATE) 등록
python diagnose.py --source github-skills --repo-url https://github.com/google/skills --count 5 --private

# 3. 특정 배치 ID의 테스트 스킬 일괄 회수
python diagnose.py --cleanup-batch bulk-20261204-093000
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 가명 엔진(`sample-ge-app-id`) 및 결정론적 모의 스킬 합성 시드를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-09**, **TC-NFR-01**~**TC-NFR-05** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID, PII 0건, 4대 표준 라벨 포함 확인.
  3. 오프라인/비대화형 환경에서 타임아웃 방어 및 무정지 실행 보장.

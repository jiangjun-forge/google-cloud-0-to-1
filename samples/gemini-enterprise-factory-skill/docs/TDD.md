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

본 문서는 `gemini-enterprise-factory-skill`의 기능 요구 사항(`FR-01`~`FR-08`) 및 비기능 요구 사항(`NFR-01`~`NFR-05`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 20개 CLI 옵션(`--source`, `--count`, `--repo-url`, `--topic`, `--input-path`, `--private`, `--cleanup-batch` 등) 파싱 정합성을 검증한다.
- **4대 소스 벌크 합성 가상 실행 검증 (`--dry-run`)**: 외부 API 호출 없이 `logs`, `docs`, `web`, `github-skills` 소스별 N개 `SKILL.md` 컴파일, 사전 슬러그 중복 제거, `ALL_USERS` 기본 노출 및 `--private` 분기를 검증한다.
- **보안, SSRF, PII, 라벨링 검증**: `--repo-url` HTTPS/사설 IP 차단, 양방향 PII 마스킹, 4대 표준 라벨, `sample-project-id` 가명화 및 2.0초 타임아웃 폴백을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01**, **FR-04** (다중 소스 벌크, `github-skills`, 웹 검색 합성) | **TC-02**, **TC-03** | `--source=web`/`github-skills` 벌크 합성 및 슬러그 생성 확인 |
| **FR-02**, **FR-03** (BigQuery 로그 및 사내 문서 분해) | **TC-04** | `--source=docs --private` 분해 및 비공개 초안 확인 |
| **FR-05**, **FR-07** (`ALL_USERS`, `--private`, 중복 제거, 회수) | **TC-03**, **TC-05** | 기본 `ALL_USERS` 대 `--private` 및 `--cleanup-batch` 경로 확인 |
| **FR-06**, **FR-08** (`SKILL.md` 컴파일, 4대 라벨, 타임아웃 폴백) | **TC-02**, **TC-06** | `skillAgentDefinition`, 4대 표준 라벨 및 오프라인 폴백 확인 |
| **NFR-01**~**NFR-05** (단일 실행, PII, 가상 실행, 타임아웃, 라벨) | **TC-01**, **TC-02**, **TC-06** | 20개 옵션 출력, 가명화, 비대화형 무정지 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 20개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 스킬 명세 생성 검증
- **검증 대상**: `FR-01`, `FR-06`, `NFR-02`, `NFR-03`, `NFR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, `sample-project-id` 기반 `SKILL.md`/`skillAgentDefinition` 명세 및 `report.md` 생성

### TC-03: 웹 주제 기반 다건 스킬 합성 및 배치 ID 부여 검증
- **검증 대상**: `FR-01`, `FR-04`, `FR-05`, `FR-07`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --source web --topic "제조업 구매 및 품질 설비 점검" --count 5`
- **기대 결과 (Pass 기준)**: 3계층 케밥 케이스 슬러그 5건 합성, `ALL_USERS` 기본 노출 및 고유 `batch-id` 부여 확인

### TC-04: 공개 GitHub 스킬 저장소 임포트 및 비공개 초안 검증
- **검증 대상**: `FR-01`, `FR-03`, `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --source github-skills --repo-url https://github.com/google/skills --count 5 --private`
- **기대 결과 (Pass 기준)**: 공개 스킬 저장소 임포트 및 `--private` 비공개 초안(`PRIVATE`) 시뮬레이션 통과

### TC-05: 배치 ID 일괄 회수 시뮬레이션 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --cleanup-batch bulk-20261204-093000`
- **기대 결과 (Pass 기준)**: 지정 `batch-id` 일괄 회수 시뮬레이션 정상 수행 및 실제 자원 미삭제 확인

### TC-06: 비대화형 파이프 입력 방어 및 비식별화 검증
- **검증 대상**: `FR-08`, `NFR-01`, `NFR-04`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환 및 실환경 프로젝트 ID, PII 0건 확인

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
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID, PII 0건, 4대 표준 라벨 포함 확인.
  3. 오프라인/비대화형 환경에서 타임아웃 방어 및 무정지 실행 보장.

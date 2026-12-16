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

# 테스트 설계서 (TDD): Google Cloud Well-Architected Framework(WAF) 명세 린터 (`gcp-waf-linter`)

본 문서는 `gcp-waf-linter`의 기능 요구 사항(`FR-01`~`FR-08`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-08`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 및 무의존 실행 검증**: Python 3 표준 라이브러리만으로 `--help` 및 11개 CLI 옵션(`--path`, `--profile`, `--min-score`, `--fail-on-gate`, `--format`, `--output`, `--baseline`, `--deprecation-catalog` 등) 파싱을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 내장 결함 표본(`sample-corp`)으로 25개 루브릭 채점, 내부 논리 모순 검출 및 보완 처방 생성을 1초 이내에 검증한다.
- **CI/CD 게이트 및 JSON 출력 검증**: `--fail-on-gate`, `--min-score`, `--format json`, `--baseline` 비교 동작과 종료 코드(`0` 대 `2`)를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **FR-01** (`*.md` 전수 스캔 및 계층형 설정) | **TC-01** | `--path ./docs` 지정 경로 하위 모든 `*.md` 전수 수집 확인 |
| **FR-02** (요구 사항 ID 교차 참조 검증) | **TC-02** | `R-01` 교차 참조 및 고아/유령 ID 검출 확인 |
| **FR-03** (내부 논리 모순 교차 검출) | **TC-03** | `R-22` 논리 모순(`Read-Only` 대 DML 등) 검출 확인 |
| **FR-04** (`(Proposed)` 태깅 및 가독성 분석) | **TC-04** | `R-04`, `R-23`, `R-24` 근거 표기 누락 및 모호어 검출 확인 |
| **FR-05** (7대 차원 25개 항목 100점 채점) | **TC-05** | `--profile agent` 25개 루브릭 점수 및 WAF 5대 기둥 집계 확인 |
| **FR-06** (PII, 시크릿, 최신 GCP 스택 감사) | **TC-06** | 퇴역 모델, 구형 SDK, 시크릿 잔존 업그레이드 가이드 확인 |
| **FR-07** (`--dry-run` 모의 명세 채점 모드) | **TC-07** | `--dry-run` 1초 내 `sample-corp` 채점 및 감점 검출 확인 |
| **FR-08** (`report.md`, JSON 출력 및 4대 라벨 점검) | **TC-08** | `--format json --output` 및 `report.md` 4대 라벨 점검 확인 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **NFR-01** (무의존성 결정론적 실행) | **TC-NFR-01** | 동일 입력 2회 실행 시 100% 동일 점수 및 `--help` 확인 |
| **NFR-02** (비대화형 CI/CD 게이트 호환) | **TC-NFR-02** | `--min-score 100 --fail-on-gate` 시 종료 코드 `2` 및 무정지 확인 |
| **NFR-03** (민감 정보 비식별화) | **TC-NFR-03** | `sample-project-id`/`sample-corp` 가명 유지 및 PII 0건 확인 |
| **NFR-04** (기본 리전 및 거버넌스 규약 감사) | **TC-NFR-04** | `asia-northeast3`/`global` 리전 및 4대 라벨 기준 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 지정 경로 하위 `*.md` 전수 스캔 검증
- **검증 대상**: `FR-01`
- **사전 조건**: 로컬 `docs/*.md` 파일 존재
- **실행 명령**: `python diagnose.py --path ./docs`
- **기대 결과 (Pass 기준)**: 파일명 관례와 무관하게 `docs/` 하위 모든 `*.md`가 수집되며 `report.md` 및 숨김 폴더는 제외

### TC-02: 요구 사항 ID 교차 참조(`R-01`) 정적 검증
- **검증 대상**: `FR-02`
- **사전 조건**: 요구 사항 문서와 설계 문서가 포함된 `./docs` 경로
- **실행 명령**: `python diagnose.py --path ./docs`
- **기대 결과 (Pass 기준)**: `R-01` 항목이 `BR-*`, `FR-*`, `NFR-*` 교차 참조 정합성을 판정하여 고아 및 유령 ID 유무를 출력

### TC-03: 명세 내부 논리 모순(`R-22`) 검출 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 모의 결함 표본에서 `Read-Only` 대 DML 등 내부 논리 모순(`R-22`)을 정적 검출하여 감점 사유 출력

### TC-04: 수치 근거성(`(Proposed)`) 및 가독성 분석 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 미태깅 수치(`R-04`), 장문 만연체 및 헤딩 건너뛰기(`R-23`), 검증 불가 모호어(`R-24`) 검출 결과 출력

### TC-05: 7대 아키텍처 차원 25개 루브릭 채점 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 로컬 `docs/*.md` 파일 존재
- **실행 명령**: `python diagnose.py --path ./docs --profile agent`
- **기대 결과 (Pass 기준)**: 25개 루브릭 항목(항목당 4점, 100점 만점) 채점 및 WAF 5대 기둥 집계 표 정상 출력

### TC-06: 최신 Google Cloud 스택 업그레이드 및 보안 잔존 감사 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 퇴역 AI 모델, 구형 SDK, 시크릿 패턴 잔존 검출 및 최신 업그레이드 가이드 출력

### TC-07: 가상 실행(`--dry-run`) 스모크 테스트 모드 검증
- **검증 대상**: `FR-07`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 1초 내 종료 코드 `0` 반환, `sample-corp` 모의 결함 표본 채점 및 보완 처방 생성

### TC-08: JSON 및 마크다운 리포트 산출과 4대 라벨 점검 검증
- **검증 대상**: `FR-08`
- **사전 조건**: 쓰기 가능 임시 경로
- **실행 명령**: `python diagnose.py --dry-run --format json --output /tmp/waf_test.json`
- **기대 결과 (Pass 기준)**: 유효한 JSON 리포트 생성 및 `report.md` 내 25개 루브릭, 4대 표준 라벨(`R-17`) 점검 항목 포함

### TC-NFR-01: 무의존성 결정론적 실행 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: Python 3 표준 라이브러리 실행 환경
- **실행 명령**: `python diagnose.py --help && python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 패키지 없이 11개 CLI 옵션 출력 및 동일 입력 2회 실행 시 100% 동일 총점 반환

### TC-NFR-02: 비대화형 CI/CD 게이트 종료 코드 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run --min-score 100 --fail-on-gate`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 `HOLD` 판정 시 종료 코드 `2` 반환

### TC-NFR-03: 민감 정보 비식별화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-07** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: `sample-project-id`, `sample-corp` 가명 유지 및 실제 기업명, 실명, API Key 0건 확인

### TC-NFR-04: 기본 리전 및 거버넌스 규약 감사 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-07** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 거버넌스 항목 검사
- **기대 결과 (Pass 기준)**: 일반 인프라 기본 리전 `asia-northeast3`, Gemini 호출 리전 `global` 및 4대 표준 라벨 기준 적용 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 내장 모의 아키텍처 명세(결함 포함 표본)로 루브릭 채점 시뮬레이션을 실행한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `-p`, `--project` | `str` | `""` (환경 변수 또는 활성 프로젝트) | 참고용 Google Cloud 프로젝트 ID(미입력 시 `gcloud` 활성 프로젝트 사용). |
| `--baseline` | `str` | `""` (`BASELINE_REPORT`) | 점수 및 `FAIL`/`WARN` 변화량을 비교할 이전 JSON 리포트 파일 경로. |
| `--deprecation-catalog` | `str` | `""` (`DEPRECATION_CATALOG`) | 기본 영구 종료 목록에 추가할 커스텀 퇴역 정책 JSON 파일 경로. |
| `--fail-on-gate` | flag (`bool`) | `False` | 게이트 판정이 `HOLD`일 때 종료 코드 2로 종료한다. |
| `--format` | `str` (`markdown`, `json`) | `markdown` | 출력 리포트 형식. |
| `--min-score` | `int` | `80` | `PASS` 게이트 통과 최소 점수(0~100). |
| `--output` | `str` | `""` (`report.md`) | 리포트 저장 경로(미지정 시 샘플 디렉터리의 `report.md` 저장). |
| `--path` | `str` | `""` (`SPEC_PATH`) | 평가할 마크다운 파일 또는 디렉터리 경로(디렉터리 지정 시 하위 `*.md` 전수 스캔, 쉼표 복수 가능). |
| `--profile` | `str` (`auto`, `agent`, `general`) | `auto` (`WAF_PROFILE`) | 워크로드 프로파일(`auto`: AI/에이전트 자동 감지, `agent`, `general`). |

### 테스트 조합 호출 예시

```bash
# 1. 프로젝트 설계 문서 폴더 전수 스캔 및 85점 CI/CD 게이트 강제
python diagnose.py --path ./docs --profile agent --min-score 85 --fail-on-gate

# 2. 이전 JSON 기준선 대비 점수 변화량 비교 및 JSON 저장
python diagnose.py --path ./docs --baseline prev_report.json --format json --output current_report.json

# 3. 커스텀 퇴역 정책 카탈로그 병합 감사
python diagnose.py --path ./docs --deprecation-catalog ./custom_eol.json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 의도적 설계 결함이 포함된 `sample-corp` 모의 명세 표본과 가명 프로젝트(`sample-project-id`)를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-08**, **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` (`TC-NFR-02`는 의도된 종료 코드 `2` 확인).
  2. 동일 입력 재실행 시 100% 동일한 점수 반환(결정론성 검증).
  3. `report.md` 내 실환경 프로젝트 ID, PII 0건 확인.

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

# 기술 상세 설계서 (TDD): Google Cloud Well-Architected Framework(WAF) 명세 린터 (`gcp-waf-linter`)

본 문서는 `gcp-waf-linter` 도구의 CLI 인터페이스, 환경 변수 폴백 규격, 기능 요구 사항(FR-01~) 및 산출물 검증 기준을 정의한다. 비즈니스 배경은 [BRD](BRD.md)에서, 4계층 시스템 토폴로지와 시퀀스 다이어그램, 25개 루브릭 상세 및 비기능 거버넌스(NFR-01~)는 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (요구 사항 추적성 및 내부 논리 모순 검증) | **NFR-01** (무의존성 결정론적 실행) | **FR-02** (요구 사항 ID 교차 참조 및 논리 모순 검출) | `diagnose.py` (`evaluate_rubric`, `detect_internal_contradictions`) |
| **BR-02** (수치 환각 방지 및 가독성 평가) | **NFR-01** (무의존성 결정론적 실행) | **FR-03** (`(Proposed)` 태깅 및 장문, 모호어 분석) | `diagnose.py` (`evaluate_rubric`, `analyze_readability`) |
| **BR-03** (Google Cloud 7대 아키텍처 차원 및 SAIF 채점) | **NFR-02** (비대화형 CI/CD 게이트 호환) | **FR-04** (7대 차원 25개 항목 100점 루브릭 채점) | `diagnose.py` (`evaluate_rubric`) |
| **BR-04** (Dry-run 및 지정 경로 `*.md` 전수 평가 지원) | **NFR-03** (민감 정보 비식별화) | **FR-01**, **FR-05** (`*.md` 전수 스캔 및 `--dry-run` 모드) | `diagnose.py` (`collect_markdown_files`, `auto_detect_docs`, `get_mock_bundle`) |
| **BR-05** (비식별화, Google Cloud 최신 업그레이드 및 라벨링) | **NFR-04** (자원 거버넌스 및 라벨링 규약) | **FR-04** (PII/시크릿/최신 서비스, 모델, SDK 감사 및 라벨 안내) | `diagnose.py` (`evaluate_rubric`, `detect_gcp_upgrade_recommendations`, `generate_markdown_report`) |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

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

### 실전 호출 예시

```bash
# 1. 내장 결함 표본 가상 실행 스모크 테스트
python diagnose.py --dry-run

# 2. 프로젝트 설계 문서 폴더 전수 스캔 및 85점 CI/CD 게이트 강제
python diagnose.py --path ./docs --profile agent --min-score 85 --fail-on-gate

# 3. 이전 JSON 기준선 대비 점수 변화량 비교 및 JSON 저장
python diagnose.py --path ./docs --baseline prev_report.json --format json --output current_report.json

# 4. 커스텀 퇴역 정책 카탈로그 병합 감사
python diagnose.py --path ./docs --deprecation-catalog ./custom_eol.json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

설정값은 다음 5단계 우선순위로 확정된다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 리포트 헤더 참고용 Google Cloud 프로젝트 ID | `-p`/`--project` > `.env` > `gcloud config get-value project` > `sample-project-id` |
| `SPEC_PATH` | 평가 대상 마크다운 파일 또는 디렉터리 경로 | `--path` > `.env` > 현재 디렉터리 `docs/` 또는 루트 하위 `*.md` 자동 탐지 |

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-04** | **계층형 환경 설정 및 디렉터리 하위 `*.md` 전수 스캔** | CLI 인자(`--config`, `--dry-run`, `-p`/`--project`, `--path`, 파일 및 디렉터리 혼합과 쉼표 복수 경로 지원) > `.env`(`SPEC_PATH`) > `gcloud config` 활성 프로젝트 > 현재 디렉터리 `docs/` 또는 루트 하위 모든 `*.md` 전수 수집(`report.md` 및 숨김 폴더 제외, 파일명 제약 없음) 순으로 입력을 확정한다. |
| **FR-02** | **BR-01** | **요구 사항 ID 교차 참조 및 내부 논리 모순 검출** | 전체 `*.md` 합본 내에서 정의된 요구 사항 ID(`BR-*`, `REQ-*`, `PRD-*`, `CON-*`, `FR-*`, `NFR-*`)가 파일명과 무관하게 2회 이상 교차 참조되는지 검증하고, `Read-Only` 선언 대 직접 DML 충돌, PII 마스킹 대 원문 로깅 충돌, SLA 대 동기 타임아웃 역전을 검출한다. |
| **FR-03** | **BR-02** | **수치 근거성(`(Proposed)` 태깅) 및 가독성 분석** | 지연 시간(`ms`/`s`), 가용성/정확도(`%`), 비용(`$`/`USD`), 동시성(`RPS`/`QPS`) 수치가 포함된 문장의 근거 표기 누락과 180자 초과 장문 만연체, 헤딩 계층 건너뛰기, 검증 불가 모호어를 탐지한다. |
| **FR-04** | **BR-03, BR-05** | **7대 아키텍처 차원 및 최신 GCP 버전 업그레이드 감사** | 총 25개 실전 루브릭 항목(항목당 4점 = 100점 만점: 자율성 경계, Agent 토폴로지, SAIF 보안, 신뢰성/멱등성, 관측성/Eval/WORM/4대 라벨링, 지연/토큰 경제성, ADR/모순/가독성/구형 명칭, 퇴역 AI 모델, 구형 SDK 및 레거시 인프라 업그레이드 가이드)을 채점한다. |
| **FR-05** | **BR-04** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 실행 시 의도적 설계 결함이 포함된 `sample-corp` 모의 명세 표본을 평가하여 감점 검출 및 보완 처방 생성이 정상 동작함을 1초 이내에 검증한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md` 또는 `--output` JSON)**: 실행 시 25개 항목별 `PASS`/`WARN`/`FAIL` 배점, WAF 5대 기둥 집계, 내부 모순 검출 결과, 업그레이드 권고 및 보완 처방을 저장한다.
- **스모크 테스트 검증**:
  - `python diagnose.py --help` 실행 시 종료 코드 0과 함께 전체 11개 CLI 옵션이 출력되어야 한다.
  - `python diagnose.py --dry-run` 실행 시 외부 호출 없이 `sample-project-id` / `sample-corp` 가명으로 `report.md`가 정상 생성되어야 한다.

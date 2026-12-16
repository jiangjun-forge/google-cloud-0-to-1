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

# 시스템 설계서 (SDD): Google Cloud Well-Architected Framework(WAF) 명세 린터 (`gcp-waf-linter`)

본 문서는 Spec-Driven Development 환경의 프로젝트 마크다운(`*.md`) 명세 문서를 대상으로 Google Cloud Well-Architected Framework(WAF) 7대 아키텍처 차원, 내부 논리 모순 교차 검증 및 가독성을 25개 항목 100점 만점 루브릭으로 정적 채점하는 시스템 아키텍처, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 규약을 정의한다. 비즈니스 배경은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User Interaction"]
        CLI["아키텍트 리뷰 CLI (diagnose.py)"]
        SpecDocs["지정 경로 하위 모든 *.md 전수 입력 (파일명 제약 없음)"]
    end
    subgraph Layer2["Layer 2: Security & IAM Boundary"]
        LocalGate["완전 로컬 정적 감사 (외부 전송 및 쓰기 없음)"]
    end
    subgraph Layer3["Layer 3: Hosting Runtime & Sandbox"]
        TraceEval["추적성 및 (Proposed) 근거성 분석기"]
        RubricEval["Agent 경계 및 5대 기둥 루브릭 채점기"]
    end
    subgraph Layer4["Layer 4: Target Backend & Data"]
        Report["평가 리포트 및 보완 처방 (report.md)"]
    end

    CLI --> SpecDocs
    SpecDocs --> LocalGate
    LocalGate --> TraceEval
    LocalGate --> RubricEval
    TraceEval --> Report
    RubricEval --> Report
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Arch as 클라우드 아키텍트 / 리뷰어
    participant CLI as 평가 CLI (diagnose.py)
    participant Loader as 마크다운 로더 (*.md 전수 스캔 / Mock)
    participant Logic as 모순 및 가독성 분석기
    participant Rubric as 7대 아키텍처 차원 루브릭 엔진
    participant Report as 평가 리포트 생성기 (report.md)

    Arch->>CLI: python diagnose.py (또는 --dry-run / --path)
    CLI->>Loader: 지정 경로 하위 모든 *.md 수집 (report.md 및 숨김 폴더 제외)
    Loader-->>CLI: 합산 원문 텍스트 및 섹션 구조 반환

    rect rgb(240, 245, 255)
    note right of CLI: 7대 아키텍처 차원 및 모순, 가독성 정적 감사 (25개 항목)
    CLI->>Rubric: evaluate_rubric() (추적성, Agent 제어 경계, SAIF 보안, 신뢰성, 관측성, 경제성)
    Rubric-->>CLI: 항목별 PASS/WARN/FAIL 배점
    CLI->>Logic: detect_internal_contradictions() & analyze_readability()
    Logic-->>CLI: 논리 모순, 180자 초과 장문, 헤딩 건너뛰기, 모호어 검출 결과
    end

    CLI->>Report: generate_markdown_report()
    Report-->>Arch: 총점(100점 만점), 감점 사유, 보완 처방 및 report.md 저장
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

- **핵심 설계 원리 (Core Design Rationale)**: AI 코딩 에이전트가 생성한 설계 문서는 외형은 정돈되어 보이지만 요구 사항 ID 누락, 수치 환각, 내부 논리 모순, 퇴역 모델/SDK 기재가 빈번하다. 본 린터는 외부 LLM이나 클라우드 API 없이 Python 3 표준 라이브러리만으로 100% 결정론적인 25개 항목(항목당 4점, 100점 만점) 정적 루브릭을 실행한다.
- **7대 아키텍처 차원 및 모순, 가독성 루브릭 (25개 항목)**:
  1. **자율성 경계 및 성공 기준 (`R-01`~`R-04`)**: 요구 사항 ID 교차 참조, 읽기 전용 Agent/실행 평면 분리, HITL 승인 게이트, 정량 수치 `(Proposed)` 태깅
  2. **Agent 토폴로지, 컴퓨트 및 도구 (`R-05`~`R-07`)**: 런타임(`Agent Engine`, `Cloud Run`, `GKE`) 배치, 도구/메모리 경계, Mermaid 다이어그램
  3. **SAIF 보안, 프라이버시 및 컴플라이언스 (`R-08`~`R-11`)**: 양방향 PII 마스킹, `Model Armor` 적대적 차단, CMEK/VPC-SC, 시크릿 미노출
  4. **신뢰성, 회복 탄력성 및 상태 무결성 (`R-12`~`R-14`)**: 다중 영역 `RTO`/`RPO`, 비동기 멱등성 잠금, 타임아웃/백오프/폴백 경로
  5. **관측성, 감사 추적 및 평가 파이프라인 (`R-15`~`R-17`)**: OpenTelemetry/Eval CI/CD 게이트, WORM 불변 감사 로그, 4대 표준 라벨링
  6. **지연 시간 최적화 및 토큰 경제성 (`R-18`~`R-19`)**: 종단간 `p95`/`TTFT` 목표, 토큰 상한, 캐시 TTL, 스캔 절감
  7. **ADR, 논리 모순 교차 검증 및 가독성 (`R-20`~`R-25`)**: 트레이드오프 근거화, MVP vs Scale 분리, 명세 내부 논리 모순 교차 검출(`Read-Only` vs DML, PII 마스킹 vs Raw 로깅, SLA vs 타임아웃 역전, `text-multilingual-embedding-002` MRL 오용, `VPC-SC` vs `allUsers`), 장문 만연체, 헤딩 계층 건너뛰기, 깨진 상대 링크 및 모호어(Weasel Words) 검출, Google Cloud 최신 서비스, 모델 및 SDK 업그레이드 가이드 추출
- **WAF 5대 기둥 매핑**: 25개 항목은 Google Cloud WAF 5대 기둥(`Operational Excellence`, `Security, Privacy & Compliance`, `Reliability`, `Cost Optimization`, `Performance Optimization`)으로 집계되며, 부정 문맥(`out of scope`, `TBD`, `제외` 등)은 `WARN`으로 방어한다.
- **보안 및 최소 권한 경계**: 완전 로컬 정적 분석으로 동작하므로 외부 네트워크 전송, 클라우드 API 호출, GCP IAM 권한이 전혀 필요 없다.
- **복원력 및 폴백 설계**: `--dry-run` 모드에서 결함이 포함된 `sample-corp` 모의 명세 표본을 1초 이내에 채점하며, CI/CD 게이트(`--fail-on-gate`, `--min-score`, `--baseline`, `--format json`)에서 비대화형으로 즉시 종료 코드를 반환한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (무의존성 결정론적 실행)**: Python 3 표준 라이브러리만으로 동작하며 외부 LLM 호출이나 클라우드 과금 없이 동일한 입력에 대해 100% 일관된 루브릭 점수를 반환한다.
- **NFR-02 (비대화형 CI/CD 게이트 호환)**: `--dry-run` 및 일반 실행 시 `not sys.stdin.isatty()` 환경에서도 입력 대기 없이 종료하며, `--fail-on-gate` 지정 시 `HOLD` 판정에서 종료 코드 `2`를 반환한다.
- **NFR-03 (민감 정보 비식별화)**: 내장 모의 문서 및 기본 리포트(`report.md`)에 특정 기업명, 실명, 사내 도메인, 실제 API Key를 포함하지 않고 `sample-project-id` 및 `sample-corp` 가명만 사용한다.
- **NFR-04 (기본 리전 및 거버넌스 규약 감사)**: 설계서 감사 시 일반 인프라 기본 리전(`asia-northeast3`), Gemini 호출 리전(`global`) 및 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gcp-waf-linter`, `env=sample`, `created-by=customer-engineer`) 기준을 일관되게 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (지정 경로 `*.md` 전수 수집 및 계층형 설정) | **FR-01** (`*.md` 전수 스캔 및 계층형 설정) | `diagnose.py` (`collect_markdown_files`, `auto_detect_docs`) |
| **BR-02** (요구 사항 ID 교차 참조 정적 검증) | **FR-02** (요구 사항 ID 교차 참조 검증) | `diagnose.py` (`evaluate_rubric` `R-01`) |
| **BR-03** (명세 내부 논리 모순 교차 검출) | **FR-03** (내부 논리 모순 교차 검출) | `diagnose.py` (`detect_internal_contradictions`) |
| **BR-04** (수치 근거성 및 가독성 평가) | **FR-04** (`(Proposed)` 태깅 및 가독성 분석) | `diagnose.py` (`evaluate_rubric`, `analyze_readability`) |
| **BR-05** (WAF 7대 차원 25개 루브릭 채점) | **FR-05** (7대 차원 25개 항목 100점 채점) | `diagnose.py` (`evaluate_rubric`) |
| **BR-06** (최신 스택 업그레이드 및 보안 잔존 감사) | **FR-06** (PII, 시크릿, 최신 GCP 스택 감사) | `diagnose.py` (`detect_gcp_upgrade_recommendations`) |
| **BR-07** (가상 실행 스모크 테스트 지원) | **FR-07** (`--dry-run` 모의 명세 채점 모드) | `diagnose.py` (`get_mock_bundle`) |
| **BR-08** (평가 리포트 산출 및 4대 라벨링 감사) | **FR-08** (`report.md`, JSON 출력 및 4대 라벨 점검) | `diagnose.py` (`generate_markdown_report`), `report.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (지정 경로 `*.md` 전수 수집 및 계층형 설정) | **NFR-01** (무의존성 결정론적 실행) |
| **BR-02** (요구 사항 ID 교차 참조 정적 검증) | **NFR-01** (무의존성 결정론적 실행) |
| **BR-03** (명세 내부 논리 모순 교차 검출) | **NFR-01** (무의존성 결정론적 실행) |
| **BR-04** (수치 근거성 및 가독성 평가) | **NFR-01** (무의존성 결정론적 실행) |
| **BR-05** (WAF 7대 차원 25개 루브릭 채점) | **NFR-02** (비대화형 CI/CD 게이트 호환) |
| **BR-06** (최신 스택 업그레이드 및 보안 잔존 감사) | **NFR-03** (민감 정보 비식별화) |
| **BR-07** (가상 실행 스모크 테스트 지원) | **NFR-03** (민감 정보 비식별화) |
| **BR-08** (평가 리포트 산출 및 4대 라벨링 감사) | **NFR-04** (기본 리전 및 거버넌스 규약) |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

### FR-01: 계층형 환경 설정 및 지정 경로 `*.md` 전수 스캔
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--path`) > `.env`(`SPEC_PATH`) > `gcloud config` 활성 설정 > 현재 디렉터리 `docs/` 또는 루트 하위 모든 `*.md` 전수 수집(`report.md` 및 숨김 폴더 제외, 파일명 제약 없음) 순으로 입력을 확정한다.

### FR-02: 요구 사항 ID 교차 참조 정적 검증
- **연관 BR**: `BR-02`
- **구현 상세**: 전체 `*.md` 합본 내에서 정의된 요구 사항 식별자(`BR-*`, `REQ-*`, `PRD-*`, `CON-*`, `FR-*`, `NFR-*`)가 설계 및 테스트 명세에 누락 없이 교차 참조되는지(`R-01`) 검증하고 고아 및 유령 ID를 보고한다.

### FR-03: 명세 내부 논리 모순 교차 검출
- **연관 BR**: `BR-03`
- **구현 상세**: `Read-Only` 선언 대 직접 DML 충돌, PII 마스킹 대 원문 로깅 충돌, SLA 목표 대 동기 타임아웃 역전, `text-multilingual-embedding-002` MRL 오용, `VPC-SC` 대 `allUsers` 충돌 등 명세 내부 논리 모순을 정적 검출한다.

### FR-04: 수치 근거성(`(Proposed)` 태깅) 및 가독성 분석
- **연관 BR**: `BR-04`
- **구현 상세**: 지연 시간(`ms`/`s`), 가용성/정확도(`%`), 비용(`$`/`USD`), 동시성(`RPS`/`QPS`) 수치가 포함된 문장의 출처 또는 `(Proposed)` 표기 누락과 180자 초과 장문 만연체, 헤딩 계층 건너뛰기, 검증 불가 모호어를 탐지한다.

### FR-05: 7대 아키텍처 차원 25개 루브릭 100점 채점
- **연관 BR**: `BR-05`
- **구현 상세**: 워크로드 프로파일(`--profile auto|agent|general`)에 따라 총 25개 실전 루브릭 항목(항목당 4점 = 100점 만점)을 채점하고 Google Cloud WAF 5대 기둥 점수 및 `PASS`/`HOLD` 게이트 판정을 산출한다.

### FR-06: 최신 Google Cloud 스택 업그레이드 및 보안 잔존 감사
- **연관 BR**: `BR-06`
- **구현 상세**: 설계서 내 개인 식별 정보(PII), 시크릿 패턴, 구형 제품 명칭, 퇴역 AI 모델, 구형 SDK 및 레거시 인프라 잔존 여부를 검사하여 최신 업그레이드 가이드를 추출한다.

### FR-07: 가상 실행(`--dry-run`) 모의 명세 채점 모드
- **연관 BR**: `BR-07`
- **구현 상세**: `--dry-run` 실행 시 의도적 설계 결함이 포함된 `sample-corp` 모의 명세 표본을 평가하여 감점 검출 및 보완 처방 생성이 정상 동작함을 1초 이내에 검증한다.

### FR-08: 평가 리포트 산출 및 4대 표준 라벨링 점검
- **연관 BR**: `BR-08`
- **구현 상세**: 채점 결과, WAF 5대 기둥 집계 및 4대 표준 라벨링(`managed-by`, `scenario`, `env`, `created-by`) 준수 점검 항목을 `report.md` 및 `--format json` 출력으로 저장한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 리포트 헤더 참고용 Google Cloud 프로젝트 ID | `-p`/`--project` > `.env` > `gcloud config get-value project` > `sample-project-id` |
| `SPEC_PATH` | 평가 대상 마크다운 파일 또는 디렉터리 경로 | `--path` > `.env` > 현재 디렉터리 `docs/` 또는 루트 하위 `*.md` 자동 탐지 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

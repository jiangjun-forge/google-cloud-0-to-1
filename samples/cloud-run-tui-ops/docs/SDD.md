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

# 시스템 설계서 (SDD): Cloud Run 다수 서비스 TUI 운영 및 카나리 롤백 가드 (`cloud-run-tui-ops`)

본 문서는 `cloud-run-tui-ops`의 4계층 시스템 아키텍처, 종단간 제어 시퀀스, 계층형 요구 사항 추적성 매핑(`BR -> FR (1:N)`, `BR/FR <-> NFR (M:N 또는 N:1)`), 기능 및 비기능 설계와 환경 변수 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 4계층 시스템 런타임 토폴로지 (`flowchart TB`)

```mermaid
flowchart TB
    subgraph L1["Layer 1: User Interaction"]
        CLI["diagnose.py CLI / TUI (gcrun)"]
        ENV[".env / 대화형 설정 마법사 (--config)"]
    end

    subgraph L2["Layer 2: Security & IAM Boundary"]
        ADC["gcloud 활성 인증 (roles/run.viewer, logging.viewer, monitoring.viewer)"]
        RO["읽기 전용 조회 경계 및 비식별화 가드 (sample-project-id)"]
    end

    subgraph L3["Layer 3: Hosting Runtime & Sandbox"]
        WRAP["Python 3 표준 라이브러리 오케스트레이터"]
        SIM["결정론적 가상 실행 엔진 (--dry-run)"]
        GCRUN["gcrun CLI (advisor / canary / watch)"]
    end

    subgraph L4["Layer 4: Target Backend & Data"]
        RUN["Cloud Run Admin API (서비스, 리비전, 트래픽)"]
        OBS["Cloud Logging & Cloud Monitoring (5xx, p95)"]
        RPT["report.md / --json 감사 산출물"]
    end

    ENV --> CLI
    CLI --> ADC
    ADC --> RO
    RO --> WRAP
    WRAP --> SIM
    WRAP --> GCRUN
    GCRUN --> RUN
    GCRUN --> OBS
    SIM --> RPT
    WRAP --> RPT
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (`sequenceDiagram`)

```mermaid
sequenceDiagram
    actor SRE as 운영 담당자
    participant CLI as diagnose.py
    participant GCloud as gcloud / 환경 설정
    participant GCRun as gcrun CLI (MIT)
    participant Report as report.md / stdout

    SRE->>CLI: python diagnose.py [--dry-run]
    CLI->>GCloud: resolve_runtime_config() (CLI > .env > gcloud > 기본값)
    GCloud-->>CLI: project_id, region (asia-northeast3), service

    alt --dry-run 가상 실행
        CLI->>CLI: simulate_dry_run_diagnostic() (외부 호출 0건)
        CLI->>Report: 모의 플릿, 카나리 계획, watch 경보 저장
    else 실시간 환경 실행
        CLI->>GCRun: detect_gcrun_binary() (--version 확인)
        alt gcrun 설치됨
            CLI->>GCRun: gcrun advisor --export md / gcloud run services list
            GCRun-->>CLI: 서비스 상태 및 Advisor 소견
        else gcrun 미설치
            CLI->>GCloud: gcloud run services list --format=json 폴백
            CLI->>Report: Homebrew / 바이너리 설치 가이드 포함 저장
        end
    end
    Report-->>SRE: 요약 출력 및 report.md 경로 반환
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **외부 MIT TUI와 표준 래퍼의 역할 분리**: 원작자 `ChiYoung Choi`의 MIT 오픈소스 `gcrun` ( https://github.com/zitrocy/gcrun )이 담당하는 고속 터미널 탐색·로그 테일링·카나리 자동 롤백 기능과, `diagnose.py`가 담당하는 무의존 `--dry-run` 시뮬레이션·감사 리포트(`report.md`)·4대 라벨 거버넌스 검증을 명확히 분리해 유지보수 중복을 제거한다.
- **오픈소스 범위와 상용 애드온 경계 명시**: TUI 및 `canary`, `watch`, `advisor` CLI는 MIT 오픈소스 범위로 직접 연동하고, 로컬 브리지(`gcrun serve`) 기반 Chrome 사이드패널(`gcrun Pro`)은 별도 비공개 제품 레퍼런스로만 분리 안내한다.

### 보안 경계 및 복원력 설계
- **읽기 전용 최소 권한 기본값**: 진단기 기본 실행은 `roles/run.viewer`, `roles/logging.viewer`, `roles/monitoring.viewer` 조회 권한 범위에서 동작하며 실제 트래픽이나 서비스 구성을 자동 변경하지 않는다.
- **비대화형 안전 폴백**: `--dry-run` 모드 또는 파이프 입력(`not sys.stdin.isatty()`) 환경에서 사용자 입력 대기로 멈추지 않으며, `sample-project-id` 가명화를 통해 실환경 프로젝트 ID 노출을 방지한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (`NFR-01`~`NFR-04`)

- **NFR-01 (읽기 전용 최소 권한 및 비파괴 원칙)**: 기본 진단 시 클라우드 서비스 트래픽이나 구성을 직접 변경하지 않고 읽기 전용 조회와 처방 명령 출력만 수행한다.
- **NFR-02 (순수 Python 3 표준 라이브러리 실행)**: 외부 PyPI 패키지 설치 없이 Python 3 표준 라이브러리만으로 Linux, macOS, Windows에서 실행된다.
- **NFR-03 (외부 호출 없는 결정론적 가상 실행)**: `--dry-run` 모드에서 `gcloud`, `gcrun`, 네트워크 호출 없이 1초 이내에 모의 진단과 `report.md` 생성을 완료한다.
- **NFR-04 (비식별화 및 절대 경로 리포트 저장)**: `--dry-run` 출력과 `report.md`에 실환경 프로젝트 ID나 PII를 노출하지 않으며(`sample-project-id`), 외부 작업 디렉터리 실행 시에도 샘플 루트에 `report.md`를 저장한다.

---

## 5. 요구 사항 추적성 매핑 (`BR -> FR (1:N)`, `BR/FR <-> NFR (M:N / N:1)`)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 모듈 |
| :--- | :--- | :--- |
| **BR-01** (환경 설정 및 `gcrun` 탐지) | **FR-01** (계층형 설정 확정), **FR-02** (`gcrun` 바이너리 탐지) | `diagnose.py` (`resolve_runtime_config`, `detect_gcrun_binary`) |
| **BR-02** (플릿 및 Advisor 일괄 점검) | **FR-03** (Cloud Run 플릿 상태 및 Advisor 진단) | `diagnose.py` (`simulate_dry_run_diagnostic`, `run_live_diagnostic`) |
| **BR-03** (카나리 단계 및 롤백 계획) | **FR-04** (카나리 트래픽 단계 및 자동 롤백 기준 생성) | `diagnose.py` (`simulate_dry_run_diagnostic`) |
| **BR-04** (5xx 임계치 경보 평가) | **FR-05** (서비스별 5xx 오류율 경보 판정) | `diagnose.py` (`simulate_dry_run_diagnostic`) |
| **BR-05** (가상 실행 및 리포트 생성) | **FR-06** (`report.md` 저장 및 `--json` 구조화 출력) | `diagnose.py` (`render_markdown_report`, `main`) |
| **BR-06** (4대 표준 라벨 거버넌스) | **FR-07** (`gcloud` 처방 명령 내 4대 표준 라벨 주입) | `diagnose.py` (`STANDARD_LABELS`, `labels_cli_flag`) |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (환경 설정 및 `gcrun` 탐지) | **NFR-02**, **NFR-03** |
| **BR-02** (플릿 및 Advisor 일괄 점검) | **NFR-01** |
| **BR-03** (카나리 단계 및 롤백 계획) | **NFR-01** |
| **BR-04** (5xx 임계치 경보 평가) | **NFR-01**, **NFR-03** |
| **BR-05** (가상 실행 및 리포트 생성) | **NFR-03**, **NFR-04** |
| **BR-06** (4대 표준 라벨 거버넌스) | **NFR-04** |

---

## 6. 기능 요구 사항 상세 명세 (`FR-01`~`FR-07`)

### FR-01: 계층형 환경 설정 및 기본 리전 확정
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`-p`, `-r`, `-s`) > 환경 변수 / `.env` > `gcloud config`(`project`, `run/region`, `compute/region`) > 기본 리전(`asia-northeast3`) 순으로 실행 구성을 확정한다. `--config` 플래그 호출 시 대화형 마법사를 통해 `.env`를 생성한다.

### FR-02: 로컬 `gcrun` 바이너리 탐지 및 설치 처방
- **연관 BR**: `BR-01`
- **구현 상세**: `GCRUN_BIN`, `PATH`(`shutil.which("gcrun")`), `/usr/local/bin/gcrun` 순으로 바이너리를 탐색하고 `--version`을 조회한다. 미설치 환경에서는 Homebrew(`brew install zitrocy/tap/gcrun`) 및 GitHub Releases 다운로드 명령을 리포트에 포함한다.

### FR-03: Cloud Run 서비스 플릿 및 Advisor 진단
- **연관 BR**: `BR-02`
- **구현 상세**: `--dry-run`에서는 3개 모의 서비스(`orders-api`, `checkout-worker`, `catalog-gateway`)의 Ready 상태, 트래픽 비율, `min-instances`, 5xx/p95 지표와 `WARN`/`FAIL`/`PASS` 판정을 산출한다. 실환경에서는 `gcloud run services list` 및 `gcrun advisor --export md` 결과를 수집한다.

### FR-04: 가드형 카나리(`canary`) 트래픽 단계 및 자동 롤백 계획 생성
- **연관 BR**: `BR-03`
- **구현 상세**: `--steps`(기본값 `10,30,100`)와 `--max-error-rate`(기본값 `2.0%`) 인자를 파싱해 단계별 `gcrun canary --dry-run` 명령과 직전 안정 리비전 100% 복구 트리거 조건을 생성한다.

### FR-05: 서비스별 5xx 오류율 `watch` 경보 판정
- **연관 BR**: `BR-04`
- **구현 상세**: 서비스별 5xx 오류율을 `--max-error-rate` 임계치와 비교해 초과 서비스에 대해 `TRIGGERED` 상태를 표기하고 `gcrun watch --once --json --fail-on-alert` 자동화 명령을 제시한다.

### FR-06: 표준 `report.md` 저장 및 `--json` 구조화 출력
- **연관 BR**: `BR-05`
- **구현 상세**: `Path(__file__).resolve().parent / "report.md"`(또는 `--output` 지정 경로)에 원작자(`ChiYoung Choi`) 및 MIT 저장소 링크가 포함된 마크다운 리포트를 덮어쓴다. `--json` 플래그 지정 시 동일 결과를 UTF-8 JSON으로 표준 출력한다.

### FR-07: `gcloud` 처방 명령 내 4대 표준 라벨 주입
- **연관 BR**: `BR-06`
- **구현 상세**: `STANDARD_LABELS`(`managed-by=google-cloud-0-to-1`, `scenario=cloud-run-tui-ops`, `env=sample`, `created-by=customer-engineer`)를 `labels_cli_flag()`로 직렬화해 리포트 내 모든 `gcloud run services update` 명령에 결합한다.

---

## 7. 환경 변수(`.env.example`) 및 라벨 거버넌스 규격

- **Tier 1 공통 인프라**: `PROJECT_ID` (미입력 시 `gcloud` 활성 프로젝트 자동 탐지), `REGION` (기본값 `asia-northeast3`).
- **Tier 2 도메인 변수**: `CLOUD_RUN_SERVICE` (특정 서비스 필터, 비워 두면 전체 스캔), `GCRUN_BIN` (사용자 지정 `gcrun` 바이너리 경로).
- **4대 표준 라벨**: `--labels=managed-by=google-cloud-0-to-1,scenario=cloud-run-tui-ops,env=sample,created-by=customer-engineer`

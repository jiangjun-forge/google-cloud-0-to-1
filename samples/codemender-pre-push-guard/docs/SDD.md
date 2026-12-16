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

# 시스템 설계서 (SDD): CodeMender Git 푸시 사전 보안 검수 가드레일

본 문서는 `codemender-pre-push-guard`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 및 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User Interaction"]
        Dev["개발자 로컬 Git CLI (git push)"]
        Hook["Git pre-push 훅 및 진단기 (diagnose.py)"]
    end
    subgraph Layer2["Layer 2: Security & IAM Boundary"]
        ADC["Google ADC / gcloud OAuth 인가"]
        Gate["심각도 차단 게이트 (--fail-on=CRITICAL,HIGH)"]
    end
    subgraph Layer3["Layer 3: Hosting Runtime & Sandbox"]
        CM["CodeMender CLI 로컬 샌드박스 (cm find --diff --quick)"]
        API["Agent Platform / Vertex AI (global)"]
    end
    subgraph Layer4["Layer 4: Target Backend & Data"]
        Repo["원격 Git 저장소 (푸시 허용 또는 차단)"]
        Report["진단 리포트 (report.md)"]
    end

    Dev --> Hook
    Hook --> ADC
    ADC --> CM
    CM --> API
    API --> Gate
    Gate --> Repo
    Gate --> Report
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Dev as 개발자
    participant Git as Git pre-push 훅
    participant CM as CodeMender CLI (cm)
    participant API as Agent Platform (global)
    participant Remote as 원격 Git 저장소

    Dev->>Git: git push 실행
    Git->>CM: cm find . --diff --quick -y --plain --fail-on=CRITICAL,HIGH --model=gemini-4-hydrogen
    CM->>API: StartSession (Google ADC / OAuth 토큰)
    API-->>CM: 세션 개통 및 로컬 도구 요청 스트리밍
    CM->>CM: 로컬 샌드박스 내 변경분 및 1-hop 호출자 분석
    alt CRITICAL 또는 HIGH 취약점 검출
        API-->>CM: 취약점 리포트 반환 (exit code 1)
        CM-->>Git: 차단 신호 전달
        Git-->>Dev: 푸시 중단 및 수정 안내
    else 취약점 미검출
        API-->>CM: PASS 반환 (exit code 0)
        CM-->>Git: 통과 신호 전달
        Git->>Remote: git push 진행
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **경량 사전 검수 전략 (`--diff --quick`)**: 전체 코드베이스 심층 탐색(`--deep`)이나 익스플로잇 재현(`cm verify`) 대신 변경분과 1-hop 호출자만 빠르게 감사하는 `--diff --quick` 모드를 Git `pre-push` 훅에 결합하여 개발자 푸시 대기 시간을 최소화하면서 `CRITICAL` 및 `HIGH` 취약점 유출을 물리적으로 차단한다.
- **표준 라이브러리 단독 실행**: 외부 PyPI 패키지 설치 없이 Python 3 표준 라이브러리만으로 `cm` CLI 설치, `cm health` 인가, Git 훅 상태를 진단한다.
- **공식 참조 문서**:
  - CodeMender 공식 문서 ( https://cloud.google.com/gemini/docs/discover/codemender )

### 보안 경계 및 복원력 설계
- **로컬 샌드박스 및 최소 IAM 경계**: `roles/aiplatform.user` 및 `roles/serviceusage.serviceUsageConsumer` 권한만 사용하며, Google ADC/OAuth 토큰 기반으로 Agent Platform(`global`) 세션을 개통한다.
- **비파괴 진단 및 가상 실행 복원력**: 기본 진단 실행은 로컬 환경을 변경하지 않으며 사용자가 `--install-hook`을 명시한 경우에만 `.git/hooks/pre-push`를 생성한다. `--dry-run` 모드에서는 외부 API 호출 없이 `sample-project-id` 가명으로 전체 가드레일 점검을 시뮬레이션한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance: 1 NFR = 1 Atomic Concern)

- **NFR-01 (표준 라이브러리 단독 무의존 실행)**: 외부 PyPI 패키지 설치 없이 Python 3 표준 라이브러리만으로 동작한다.
- **NFR-02 (기본 진단 모드 로컬 Git 훅 비파괴 경계)**: `--install-hook`을 명시하지 않은 기본 실행 및 가상 실행에서는 `.git/hooks/pre-push`를 생성하거나 변조하지 않는다.
- **NFR-03 (외부 호출 없는 결정론적 가상 실행)**: `--dry-run` 모드에서 외부 CodeMender 또는 Agent Platform API를 호출하지 않고 1초 이내에 진단을 완주한다.
- **NFR-04 (실환경 프로젝트 ID 및 PII 비식별화)**: 가상 실행 출력 및 `report.md`에 실환경 프로젝트 ID와 실명 PII를 노출하지 않고 가명(`sample-project-id`)을 적용한다.

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: 연계 CI/CD 또는 클라우드 인프라 리소스를 프로비저닝할 때에는 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=codemender-pre-push-guard,env=sample,created-by=customer-engineer`).
- **기본 모델 및 리전 정책**: CodeMender 스캔 모델은 `gemini-4-hydrogen`, 호출 리전은 `global`을 기본값으로 고정한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (CodeMender 환경 상태 및 인가 검증) | **FR-01** (`cm --version` 및 `cm health` 환경 인가 진단) | `diagnose.py` (`run_diagnostics`) |
| **BR-02** (Git `pre-push` 심각도 차단 게이트 설치) | **FR-02** (`.git/hooks/pre-push` 훅 자동 설치 및 실행 권한 부여) | `diagnose.py` (`install_git_pre_push_hook`) |
| **BR-03** (경량 스캔 명령 안전 합성) | **FR-03** (`--diff --quick` 경량 검수 명령 쉘 안전 합성) | `diagnose.py` (`build_pre_push_hook_script`) |
| **BR-04** (마크다운 진단 리포트 자동 생성) | **FR-04** (`report.md` 표준 마크다운 리포트 자동 덮어쓰기) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (4대 표준 리소스 라벨링 준수) | **FR-05** (연계 CI/CD 가이드 내 4대 표준 라벨 주입) | `diagnose.py`, `README.md`, `report.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (CodeMender 환경 상태 및 인가 검증) | **NFR-01**, **NFR-03** |
| **BR-02** (Git `pre-push` 심각도 차단 게이트 설치) | **NFR-02** |
| **BR-03** (경량 스캔 명령 안전 합성) | **NFR-01** |
| **BR-04** (마크다운 진단 리포트 자동 생성) | **NFR-03**, **NFR-04** |
| **BR-05** (4대 표준 리소스 라벨링 준수) | **NFR-04** |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~, 1 FR = 1 Atomic Concern)

### FR-01: `cm --version` 및 `cm health` 환경 인가 진단
- **연관 BR**: `BR-01`
- **구현 모듈**: `run_diagnostics`
- **구현 상세**: `cm --version` 및 `cm health --plain -y` 실행으로 CodeMender CLI 설치 여부, Google ADC 인증, `aiplatform.googleapis.com` 도달성 및 프로젝트 인가 상태를 점검한다.

### FR-02: `.git/hooks/pre-push` 훅 자동 설치 및 실행 권한 부여
- **연관 BR**: `BR-02`
- **구현 모듈**: `install_git_pre_push_hook`
- **구현 상세**: `--install-hook` 지정 시 현재 Git 저장소의 `.git/hooks/pre-push`에 심각도 차단 게이트 스크립트를 설치하고 실행 권한(`chmod +x`)을 부여한다.

### FR-03: `--diff --quick` 경량 검수 명령 쉘 안전 합성
- **연관 BR**: `BR-03`
- **구현 모듈**: `build_pre_push_hook_script`
- **구현 상세**: 쉘 인젝션(CWE-78)을 방지하기 위해 인자를 안전 이스케이프하여 `cm find <path> --diff --quick -y --plain --fail-on=<fail_on> --model=<model>` 경량 검수 명령을 생성한다.

### FR-04: `report.md` 표준 마크다운 리포트 자동 덮어쓰기
- **연관 BR**: `BR-04`
- **구현 모듈**: `generate_markdown_report`
- **구현 상세**: 4대 진단 항목 결과 및 수동 검수 명령어를 담은 `report.md`를 스크립트 디렉터리 절대 경로에 자동 기록 및 갱신한다.

### FR-05: 연계 CI/CD 가이드 내 4대 표준 라벨 주입
- **연관 BR**: `BR-05`
- **구현 모듈**: `STANDARD_LABELS`
- **구현 상세**: 리포트 및 연계 CI/CD 가이드 명령어에 `managed-by=google-cloud-0-to-1`, `scenario=codemender-pre-push-guard`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `LOCATION` | CodeMender API 호출 리전 | 기본값 `global` 적용 |
| `CM_MODEL` | CodeMender 스캔 모델 ID | 기본값 `gemini-4-hydrogen` 적용 |
| `CM_FAIL_ON` | 푸시 차단 심각도 임계치 | 기본값 `CRITICAL,HIGH` 적용 |
| `CM_TARGET_PATH` | 검수 대상 경로 또는 파일 | 기본값 `.` 적용 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.

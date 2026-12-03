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

# 기술 상세 설계서 (TDD): `codemender-pre-push-guard`

## 1. 종단간 런타임 상호작용 시퀀스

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

## 2. 요구 사항 추적성 매핑 (BRD -> TDD)

| 기술 ID | 원천 BRD | 구현 모듈 및 동작 |
| :--- | :--- | :--- |
| **FR-01** | `BR-01` | `run_diagnostics()`: `cm --version` 및 `cm health --plain -y` 실행으로 인증/도달성/인가를 점검한다. |
| **FR-02** | `BR-02` | `install_git_pre_push_hook()`: `.git/hooks/pre-push`에 `--fail-on=CRITICAL,HIGH` 차단 게이트를 설치한다. |
| **FR-03** | `BR-03` | `build_pre_push_hook_script()`: `--diff --quick -y --plain --model=gemini-4-hydrogen` 경량 검수 명령을 생성한다. |
| **FR-04** | `BR-04` | `generate_markdown_report()`: 점검 결과 및 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 `report.md`로 저장한다. |

## 3. 비기능 요구 사항 (NFR) 및 CLI 상세 옵션

- **NFR-01 (무의존 실행성)**: Python 3 표준 라이브러리만으로 동작하며 외부 PyPI 패키지 설치를 요구하지 않는다.
- **NFR-02 (비파괴 및 비식별화)**: `--dry-run` 모드에서는 `sample-project-id` 가명을 사용하고 외부 API를 호출하지 않는다.
- **세부 CLI 옵션**:
  - `-p`, `--project`: 대상 Google Cloud 프로젝트 ID (미지정 시 `gcloud config` 자동 감지)
  - `--location`: CodeMender 호출 리전 (기본값: `global`)
  - `--model`: 스캔 모델 ID (기본값: `gemini-4-hydrogen`)
  - `--fail-on`: 푸시 차단 심각도 임계치 (기본값: `CRITICAL,HIGH`)
  - `--path`: 스캔 범위 점검 대상 경로 (기본값: `.`)
  - `--install-hook`: `.git/hooks/pre-push` 훅 자동 설치
  - `--dry-run` / `--config`: 모의 가상 실행 / 대화형 `.env` 설정 마법사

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

# CodeMender Git 푸시 사전 보안 검수 가드레일 (`codemender-pre-push-guard`)

원격 저장소로 `git push`를 실행하기 직전에 로컬 환경에서 CodeMender(`cm`) AI 보안 에이전트 검수를 자동 수행하여, `CRITICAL` 및 `HIGH` 등급 보안 취약점 유출을 물리적으로 사전 차단하는 엔터프라이즈 DevSecOps 가드레일 진단 도구다. (As of 2026-12-03)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 개발 및 보안 운영 환경에서 다음과 같은 상황이 발생한다면 즉시 도입 및 점검 대상이다:
- [ ] 개발자가 `git push`를 실행한 뒤 CI/CD 파이프라인이나 외부 저장소에 취약 코드가 이미 올라간 뒤에야 보안 결함을 발견한다.
- [ ] CodeMender(`cm`) CLI 설치 상태, `aiplatform.googleapis.com` 도달성, 프로젝트 인가(`cm health`)가 정상인지 한 번에 확인하고 싶다.
- [ ] 무거운 익스플로잇 검증(`cm verify`) 없이 경량 정적 검수(`--diff --quick`)를 Git `pre-push` 훅에 결합해 개발 속도를 유지하면서 푸시 전 차단 게이트를 세우고 싶다.

---

## 2. 빠른 시작 (Quickstart)

1단계: 모의 데이터로 사전 검수 가드레일 가상 실행
```bash
python diagnose.py --dry-run
```

2단계: 대화형 환경 설정 마법사로 `.env` 생성 (선택)
```bash
python diagnose.py --config
```

3단계: 사내 활성 환경(`cm health` 및 Git 훅) 실시간 진단
```bash
python diagnose.py
```

터미널 진단 출력 미리보기:
```text
========================================================================
CodeMender Git 푸시 사전 보안 검수 가드레일 (codemender-pre-push-guard)
========================================================================
[*] 대상 프로젝트 : sample-project-id (global)
[*] 스캔 모델     : gemini-4-hydrogen
[*] 차단 임계치   : CRITICAL,HIGH
[*] 실행 모드     : 가상 실행 (--dry-run)

[1/2] CodeMender CLI, 인증 및 pre-push 가드레일 점검 중...
[2/2] 마크다운 진단 리포트(report.md) 생성 중...
------------------------------------------------------------------------
  [PASS] 1. CodeMender CLI 설치: cm version 0.23.0 (모의 시뮬레이션)
  [PASS] 2. cm health 인증 및 인가: Endpoint https://aiplatform.googleapis.com (global) | Project sample-project-id -> HEALTHY
  [PASS] 3. Git pre-push 훅 구성: cm find . --diff --quick -y --plain --fail-on=CRITICAL,HIGH --model=gemini-4-hydrogen (차단 정책 활성)
  [PASS] 4. 모의 취약점 차단 시뮬레이션: CRITICAL/HIGH 0건 검출 -> 푸시 허용 (0건 누출)
------------------------------------------------------------------------
[완료] 상세 진단 리포트가 저장되었다: report.md
```

---

## 3. 솔루션 아키텍처 및 처리 흐름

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

## 4. 조치 가이드 및 권장 설정

1. **Git `pre-push` 훅 자동 설치 및 검증**:
```bash
python diagnose.py --install-hook
```
2. **사전 보안 검수 수동 실행 (푸시 전 변경 파일 점검)**:
```bash
cm find . --diff --quick -y --plain --fail-on=CRITICAL,HIGH --model=gemini-4-hydrogen
```
3. **사내 거버넌스 4대 표준 리소스 라벨링**:
```bash
--labels=managed-by=google-cloud-0-to-1,scenario=codemender-pre-push-guard,env=sample,created-by=customer-engineer
```
- CodeMender 공식 문서 ( https://cloud.google.com/gemini/docs/discover/codemender )

---

## 5. 사전 준비 사항 (필요 IAM 권한)

| 대상 서비스 | 최소 요구 IAM 역할 (Role) | 주요 용도 |
| :--- | :--- | :--- |
| **Vertex AI / Agent Platform** | `roles/aiplatform.user` | CodeMender 서버 세션 시작 및 `Gemini Flash` 분석 호출 |
| **Service Usage** | `roles/serviceusage.serviceUsageConsumer` | 프로젝트 API 할당량 소비 및 `cm health` 인가 통과 |

---

## 6. 기술적 배경 및 아키텍처 원리 (Deep Dive)

- 세부 요구 사항 및 시퀀스 설계는 [docs/BRD.md](docs/BRD.md) 및 [docs/TDD.md](docs/TDD.md)를 참고한다.
- **경량 사전 검수 전략**: 전체 코드베이스 심층 탐색(`--deep`)이나 익스플로잇 재현(`cm verify`) 대신, 변경분과 1-hop 호출자만 빠르게 감사하는 `--diff --quick` 모드를 사용하여 개발자의 푸시 대기 시간을 최소화하면서 치명적 취약점 유출을 차단한다.

---

## 7. 리소스 정리 (Teardown) 안내

본 도구는 로컬 Git 훅(`.git/hooks/pre-push`)과 `.env`, `report.md`만 생성하며 클라우드 인프라를 프로비저닝하지 않는다.
가드레일을 비활성화하려면 `.git/hooks/pre-push` 파일과 `.env`만 삭제하면 된다.

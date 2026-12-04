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

원격 저장소로 `git push`를 실행하기 직전에 로컬 환경에서 CodeMender(`cm`) AI 보안 에이전트 검수를 자동 수행하여, `CRITICAL` 및 `HIGH` 등급 보안 취약점 유출을 물리적으로 사전 차단하는 엔터프라이즈 DevSecOps 가드레일 진단 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 개발 및 보안 운영 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] 개발자가 `git push`를 실행한 뒤 CI/CD 파이프라인이나 외부 저장소에 취약 코드가 올라간 뒤에야 보안 결함을 발견한다.
- [ ] CodeMender(`cm`) CLI 설치 상태, `aiplatform.googleapis.com` 도달성, 프로젝트 인가(`cm health`)가 정상인지 한 번에 확인하고 싶다.
- [ ] 무거운 익스플로잇 검증(`cm verify`) 없이 경량 정적 검수(`--diff --quick`)를 Git `pre-push` 훅에 결합해 푸시 전 차단 게이트를 세우고 싶다.

---

## 2. 빠른 시작 (Quickstart)

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
========================================================================
CodeMender Git 푸시 사전 보안 검수 가드레일 (codemender-pre-push-guard)
========================================================================
[*] 대상 프로젝트 : sample-project-id (global) | 스캔 모델: gemini-4-hydrogen
  [PASS] 1. CodeMender CLI 설치: cm version 0.23.0 (모의 시뮬레이션)
  [PASS] 2. cm health 인증 및 인가: Endpoint https://aiplatform.googleapis.com -> HEALTHY
  [PASS] 3. Git pre-push 훅 구성: --diff --quick --fail-on=CRITICAL,HIGH (차단 활성)
  [PASS] 4. 모의 취약점 차단 시뮬레이션: CRITICAL/HIGH 0건 검출 -> 푸시 허용
[완료] 상세 진단 리포트가 저장되었다: report.md
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--install-hook`, `--fail-on`, `--model`, `--path` 등) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 진단 및 검수 최소 IAM 권한

| 대상 서비스 | 최소 요구 IAM 역할 (Role) | 주요 용도 |
| :--- | :--- | :--- |
| **Vertex AI / Agent Platform** | `roles/aiplatform.user` | CodeMender 서버 세션 시작 및 `Gemini Flash` 분석 호출 |
| **Service Usage** | `roles/serviceusage.serviceUsageConsumer` | 프로젝트 API 할당량 소비 및 `cm health` 인가 통과 |

### 주요 조치 및 공식 문서
- **Git `pre-push` 훅 자동 설치**: `python diagnose.py --install-hook` 실행으로 차단 게이트를 설치한다.
- **수동 사전 검수**: `cm find . --diff --quick -y --plain --fail-on=CRITICAL,HIGH --model=gemini-4-hydrogen`
- **CodeMender 공식 문서**: ( https://cloud.google.com/gemini/docs/discover/codemender )
- **리소스 생성 4대 필수 라벨**: 연계 클라우드 인프라 배포 시 아래 라벨을 필수로 주입한다.
  ```bash
  --labels=managed-by=google-cloud-0-to-1,scenario=codemender-pre-push-guard,env=sample,created-by=customer-engineer
  ```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스 다이어그램, 설계 원리 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 로컬 Git 훅(`.git/hooks/pre-push`)과 `.env`, `report.md`만 생성하며 클라우드 인프라를 프로비저닝하지 않는다. 가드레일을 비활성화하려면 `.git/hooks/pre-push` 파일과 `.env`를 삭제한다.

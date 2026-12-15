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

---
name: cloud-run-tui-ops
description: >-
  Autopilot, hands-on diagnostics, and self-healing for cloud-run-tui-ops: 다수 Cloud Run 서비스 운영 환경에서 콘솔 탭 전환 피로와 카나리 롤백 지연을 해소하기 위해 원작자 ChiYoung Choi의 MIT 오픈소스 gcrun(TUI/canary/watch/advisor) 연동 상태를 점검하고 모의 플릿 및 카나리 가드 리포트를 생성하는 도구다.
---

# Cloud Run 다수 서비스 TUI 운영 및 카나리 롤백 가드 (Autopilot & Hands-on Guide)

본 스킬은 사내 엔지니어와 실무자가 `cloud-run-tui-ops` 미니 프로젝트를 **"예습(YOLO 자율 주행) -> 실습(단계별 핸즈온) -> 복습(심화 검증 및 리소스 정리)"** 3단계 학습 사이클로 완주할 수 있도록 지원하는 실행 가이드다. (As of 2026-12-15)

**Audience**: `#Architect`, `#Developer`, `#SRE`  
**Concern**: `#Operations`, `#Resilience`, `#Observability`  
**Service**: `#CloudLogging`, `#CloudMonitoring`, `#CloudRun`

---

## 1. 3단계 학습 워크플로우 한눈에 보기

```mermaid
flowchart TB
    A["Stage 1: 예습 (YOLO Autopilot)"] -->|환경 자동 감지 및 가상 실행| B["--dry-run 플릿 및 카나리 가드 시연"]
    B --> C["Stage 2: 실습 (Developer Hands-on)"]
    C -->|README 가이드에 따라 직접 입력| D["실제 Cloud Run 플릿 및 gcrun 연동 검증"]
    D --> E["Stage 3: 복습 (Deep-dive & Cleanup)"]
    E -->|결과 비교 및 설계 복습| F["사용자 확인 후 선택적 자원 정리"]
```

---

## 2. Stage 1: 예습 (Agent YOLO Autopilot)

1. `samples/cloud-run-tui-ops` 디렉터리에서 `python diagnose.py --dry-run`을 실행하여 모의 Cloud Run 플릿(`orders-api`, `checkout-worker`, `catalog-gateway`)의 Advisor 판정, 카나리 단계 계획 및 `watch` 경보 결과를 확인한다.
2. 생성된 `samples/cloud-run-tui-ops/report.md`와 원작자 MIT 원본 저장소(`https://github.com/zitrocy/gcrun`) 레퍼런스를 함께 브리핑한다.

## 3. Stage 2: 실습 (Developer Hands-on)

```bash
cd samples/cloud-run-tui-ops
python diagnose.py --config
python diagnose.py
```

- 로컬에 `gcrun`이 설치되어 있으면 `gcrun advisor` 및 `gcloud run services list` 결과를 수집하고, 미설치 시 `brew install zitrocy/tap/gcrun` 또는 GitHub Releases 설치 명령을 안내한다.

## 4. Stage 3: 복습 및 환경 보존 원칙

> [!IMPORTANT]
> **실습 환경 보존 및 자동 정리 금지**:
> 실습 과정에서 확인한 Cloud Run 서비스 및 설정은 사용자가 콘솔 UI와 `gcrun` TUI에서 직접 검증을 이어갈 수 있도록 에이전트가 임의로 자동 삭제하지 않는다. 사용자가 명시적으로 정리를 요청할 때에만 수동으로 정리한다.

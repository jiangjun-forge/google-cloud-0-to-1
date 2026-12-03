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

# 비즈니스 요구 사항 명세서 (BRD): `codemender-pre-push-guard`

## 1. 배경 및 목적
사내 개발자가 원격 Git 저장소로 코드를 푸시하기 직전에 CodeMender(`cm`) AI 보안 검수를 자동 강제하여, 치명적 보안 결함이 외부로 유출되는 사고를 사전에 차단한다.

## 2. 비즈니스 요구 사항 (BR)

| ID | 요구 사항 명칭 | 상세 내용 | 우선순위 |
| :--- | :--- | :--- | :---: |
| **BR-01** | CodeMender 환경 상태 및 인가 검증 | `cm` CLI 설치, Google Cloud ADC 인증, `aiplatform.googleapis.com` 도달성 및 프로젝트 인가(`cm health`)를 원클릭으로 점검해야 한다. | P0 |
| **BR-02** | Git `pre-push` 사전 차단 게이트 | `git push` 실행 시 `CRITICAL` 및 `HIGH` 취약점이 검출되면 원격 푸시를 즉시 차단(non-zero exit)해야 한다. | P0 |
| **BR-03** | 개발 생산성 유지를 위한 경량 스캔 | 무거운 PoC 익스플로잇 재현 대신 변경분 기반 경량 정적 스캔(`--diff --quick`)으로 개발 대기 시간을 최소화해야 한다. | P1 |
| **BR-04** | 감사 리포트 및 4대 표준 라벨 준수 | 실행 결과를 `report.md`로 기록하고, 사내 FinOps/거버넌스 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 안내해야 한다. | P1 |

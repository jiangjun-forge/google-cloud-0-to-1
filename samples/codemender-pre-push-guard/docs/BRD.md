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

## 2. 비즈니스 요구 사항 (BR, 1 BR = 1 Atomic Concern)

| ID | 요구 사항 명칭 | 상세 내용 | 우선순위 |
| :--- | :--- | :--- | :---: |
| **BR-01** | CodeMender 환경 상태 및 인가 검증 | `cm` CLI 설치, Google Cloud ADC 인증, `aiplatform.googleapis.com` 도달성 및 프로젝트 인가(`cm health`)를 원클릭으로 점검해야 한다. | P0 |
| **BR-02** | Git `pre-push` 심각도 차단 게이트 설치 | `--install-hook` 실행 시 `.git/hooks/pre-push` 훅을 설치해 `CRITICAL` 및 `HIGH` 취약점 검출 시 원격 푸시를 즉시 차단(non-zero exit)해야 한다. | P0 |
| **BR-03** | 개발 생산성 유지를 위한 경량 스캔 명령 합성 | 무거운 PoC 익스플로잇 재현 대신 변경분 기반 경량 정적 스캔(`--diff --quick`) 명령어를 쉘 인젝션 없이 안전하게 합성해야 한다. | P1 |
| **BR-04** | 마크다운 진단 리포트(`report.md`) 자동 생성 | 실행 결과와 수동 검수 명령어를 `report.md` 표준 마크다운 리포트로 자동 기록 및 갱신해야 한다. | P1 |
| **BR-05** | 사내 거버넌스 4대 표준 리소스 라벨링 준수 | 연계 CI/CD 및 클라우드 인프라 리소스 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=codemender-pre-push-guard`, `env=sample`, `created-by=customer-engineer`)을 필수로 안내해야 한다. | P1 |

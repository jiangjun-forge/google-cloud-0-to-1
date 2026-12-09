<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Gemini Enterprise 에이전트 마켓플레이스 차단 및 사내 거버넌스 진단기 (`gemini-enterprise-governance-guard`)

## 1. 배경 및 목적
Gemini Enterprise 환경에서 외부 공개 에이전트 마켓플레이스 접근 차단, 사내 승인 커스텀 에이전트 강제 정책, 미승인 스킬 체이닝 위험 및 Microsoft Entra ID(Workforce Identity Federation) SSO 400 인증 오류를 1분 만에 자동 진단하고 복구 처방을 제공하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gemini-enterprise-governance-guard`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 GE App, Workforce Pool 자동 탐지** | CLI 인자(`--ge-app-id`, `--project`), `.env`, `gcloud config` 순으로 점검 대상 프로젝트, GE App 인스턴스 및 Workforce Pool을 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **마켓플레이스 차단, 스킬 체이닝 및 WIF SSO 3대 거버넌스 진단** | `allowMarketplaceAgents` 차단 상태, 미승인 외부 웹훅 스킬 존재 여부 및 Microsoft Entra ID WIF 필수 클레임(`google.subject`, `attribute.user_email`, `attribute.display_name`) 매핑 무결성을 판정하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(`--dry-run`) 기반 무과금 사전 검증** | 외부 Discovery Engine 및 IAM API 호출 없이 내장 모의 거버넌스 데이터로 1초 이내에 3대 위험 판정을 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-04** | **자동화 파이프라인 연계용 JSON 구조화 출력** | `--json` 플래그 지정 시 3대 거버넌스 감사 결과와 `PASS`/`WARN`/`CRITICAL` 상태를 유효한 JSON 포맷으로 표준 출력하여야 한다. | 필수 (P0) |
| **BR-05** | **복구 명령어, 콘솔 조치 가이드 및 `report.md` 생성** | `gcloud iam workforce-pools providers update-oidc` 복구 명령, 마켓플레이스 차단 절차 및 콘솔 Bare URL을 `report.md`로 자동 기록하여야 한다. | 필수 (P0) |
| **BR-06** | **Workforce Identity 풀 4대 표준 라벨링 준수** | Workforce Identity 풀 공급업체 및 관련 거버넌스 리소스 생성 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-governance-guard`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/discoveryengine.viewer, roles/iam.workforcePoolViewer`) 준수 및 리소스 과금 누수 예방

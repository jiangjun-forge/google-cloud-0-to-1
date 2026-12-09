<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Gemini Enterprise 크로스 조직 커스텀 에이전트 연동 및 조직 정책 진단기 (`gemini-enterprise-agent-resolver`)

## 1. 배경 및 목적
Gemini Enterprise 웹 앱 프로젝트와 타 프로젝트 또는 타 조직의 커스텀 에이전트(Agent Engine) 연동 시 발생하는 도메인 제한 공유 조직 정책(Domain Restricted Sharing) 차단, 서비스 에이전트 IAM 권한 부재, VPC-SC 경계 위반을 1분 만에 자동 진단하고 복구 명령어를 처방하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gemini-enterprise-agent-resolver`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 교차 프로젝트 식별자 탐지** | CLI 인자(`--ge-project`, `--agent-project`, `--engine-id`), `.env`, `gcloud config` 순으로 양측 프로젝트와 Agent Engine ID를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **크로스 조직 계보 및 도메인 제한 공유(DRS) 정책 진단** | 양측 프로젝트의 부모 조직(Org ID)을 비교하여 타 조직(Cross-Org) 연동 여부를 판별하고 `constraints/iam.allowedPolicyMemberDomains` 차단 상태를 감사하여야 한다. | 필수 (P0) |
| **BR-03** | **서비스 에이전트 IAM, 런타임 식별자 및 VPC-SC 경계 감사** | GE 서비스 에이전트의 `roles/aiplatform.user` 바인딩, Agent Engine 리소스 식별자 규격 및 VPC-SC 인그레스 경계 위반 여부를 판정하여야 한다. | 필수 (P0) |
| **BR-04** | **가상 실행(`--dry-run`) 기반 무과금 사전 검증** | 외부 GCP API 호출 없이 `sample-ge-project` 및 `sample-agent-project` 모의 데이터로 4대 관문 진단을 1초 이내에 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-05** | **자동화 파이프라인 연계용 JSON 구조화 출력** | `--json` 플래그 지정 시 4대 점검 항목과 `PASS`/`WARN`/`CRITICAL` 상태를 유효한 JSON 포맷으로 표준 출력하여야 한다. | 필수 (P0) |
| **BR-06** | **복구 처방 명령어, 콘솔 가이드 및 `report.md` 생성** | IAM 바인딩 추가 및 DRS 예외 복구 CLI, Google Cloud Console Bare URL과 종합 진단 매트릭스를 `report.md`로 자동 기록하여야 한다. | 필수 (P0) |
| **BR-07** | **에이전트 연동 리소스 4대 표준 라벨링 준수** | 에이전트 연동 및 후속 리소스 생성 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-agent-resolver`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/aiplatform.user, roles/aiplatform.viewer, roles/iam.securityReviewer, roles/orgpolicy.policyViewer`) 준수 및 리소스 과금 누수 예방

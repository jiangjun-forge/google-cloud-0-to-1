<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Gemini Enterprise 도입을 위한 도메인 충돌(domain_in_use) 진단기

## 1. 배경 및 목적
Gemini Enterprise 도입 시 사내 도메인이 기존 비관리 계정에 의해 선점되어 발생하는 도메인 충돌(domain_in_use)을 진단하고, Google Workspace 라이선스 구매 없이 Cloud Identity Free를 활용하여 독립적인 엔터프라이즈 AI 환경을 배포하도록 지원하는 진단 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gemini-enterprise-domain-resolver`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 점검 도메인 자동 탐지** | CLI 인자(`-d`/`--domain`, `-p`/`--project`), `.env`, `gcloud config` 순으로 점검 대상 기업 도메인과 프로젝트를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **DNS TXT 소유권 검증 및 `domain_in_use` 선점 충돌 진단** | 외부 DNS TXT 레코드(`google-site-verification`) 존재 여부와 비관리(Unmanaged) 계정 선점으로 인한 `domain_in_use` 충돌 상태를 진단하여야 한다. | 필수 (P0) |
| **BR-03** | **Cloud Identity Free 기반 테넌트 인수 및 계정 통합 가이드** | 유료 Google Workspace 구매 없이 Cloud Identity Free로 도메인 소유권을 인수하고 미관리 계정을 통합 또는 분리(`gtempaccount.com`)하는 단계별 콘솔 가이드를 제공하여야 한다. | 필수 (P0) |
| **BR-04** | **가상 실행(`--dry-run`) 기반 무과금 사전 검증** | 외부 DNS 및 Admin API 호출 없이 `example.com` 충돌 시뮬레이션 데이터(미관리 계정 8명)로 1초 이내에 진단을 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-05** | **마크다운 진단 리포트(`report.md`) 자동 생성** | 도메인 충돌 판정 결과, DNS TXT 검증 상태 및 Google Admin Console 조치 URL을 표준 마크다운 리포트(`report.md`)로 자동 저장하여야 한다. | 필수 (P0) |
| **BR-06** | **연계 클라우드 리소스 4대 표준 라벨링 준수** | 연계된 GCP 프로젝트 및 테넌트 인프라 리소스 생성 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-domain-resolver`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/viewer`) 준수 및 리소스 과금 누수 예방

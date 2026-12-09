<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Gemini API 비용 급증 원인 진단 (`gemini-billing-spike`)

## 1. 배경 및 목적
데이터 액세스 감사 로그(Audit Logs)가 꺼져 있어도, Google Cloud 기본 모니터링 지표를 통해 **어떤 인증 수단(API 키, 서비스 계정, OAuth 등)에서 Gemini 호출 비용이 급증했는지 1분 만에 규명**하는 진단 가이드다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gemini-billing-spike`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 조회 기간 자동 탐지** | CLI 인자, `.env`, `gcloud config` 활성 설정 및 대화형 번호 선택기 순으로 분석 대상 프로젝트와 조회 기간(`-d`/`--days`)을 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **Cloud Monitoring 기본 지표 기반 자격 증명별 비용 급증 역추적** | 데이터 액세스 감사 로그가 꺼져 있더라도 `serviceruntime.googleapis.com/api/request_count` 지표를 조회하여 `apikey:`, `serviceAccount:`, `oauth2:` 유형별 호출 점유율(%)과 상위 호출 메서드를 집계하여야 한다. | 필수 (P0) |
| **BR-03** | **이상 자격 증명 차단 CLI 및 콘솔 조치 가이드 제시** | 80% 이상 트래픽이 집중된 유출 의심 API 키 또는 서비스 계정에 대한 삭제/제한 CLI 명령어와 Google Cloud Console 자격 증명 조치 URL(Bare URL)을 제공하여야 한다. | 필수 (P0) |
| **BR-04** | **가상 실행(`--dry-run`) 기반 무과금 사전 검증** | 실제 Cloud Monitoring API 호출이나 권한 없이 모의 시계열 데이터(148,250건)로 1초 이내에 진단 파이프라인을 사전 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-05** | **마크다운 진단 리포트(`report.md`) 자동 생성** | 자격 증명별 호출 점유율 표, 상위 메서드 집계 및 복구 처방을 표준 마크다운 리포트(`report.md`)로 자동 저장 및 덮어써야 한다. | 필수 (P0) |
| **BR-06** | **재발 방지 리소스 4대 표준 라벨링 준수** | 재발 방지용 예산 알림 및 로깅 리소스 생성 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-billing-spike`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/monitoring.viewer, roles/viewer`) 준수 및 리소스 과금 누수 예방

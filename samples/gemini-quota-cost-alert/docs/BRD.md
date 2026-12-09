<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Gemini API 비용 및 쿼터 임계치 실시간 경보 자동화 (`gemini-quota-cost-alert`)

## 1. 배경 및 목적
Gemini API 비용 급증 및 예산 임계치 도달 시, Cloud Pub/Sub과 Cloud Functions를 연동하여 **실시간 경보를 전송하고 API 쿼터 한도를 자동으로 0으로 차단하는 안전 아키텍처**를 검증 및 시뮬레이션하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gemini-quota-cost-alert`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 결제 계정 자동 탐지** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 프로젝트, 결제 계정, 예산 규칙 및 Pub/Sub 주제를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **예산 경보 및 서킷 브레이커 구성 정밀 진단** | Cloud Billing 예산 알림 규칙, Cloud Pub/Sub 주제, Cloud Functions 2세대 차단 핸들러 구성 상태를 자동 점검하여 등급(`PASS`/`WARN`/`FAIL`)을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 Google Cloud 과금이나 프로덕션 쿼터 차단 없이 `--dry-run` 모드로 예산 초과 JSON 페이로드와 차단 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **서킷 브레이커 조치 가이드 및 표준 리포트 생성** | 운영 실무자가 즉시 적용할 수 있는 Cloud Functions 차단 코드, 콘솔 조치 URL, 정리 절차 및 표준 리포트(`report.md`)를 자동 생성하여야 한다. | 필수 (P0) |
| **BR-05** | **표준 리소스 라벨링 적용 의무화** | 사내 거버넌스, FinOps 비용 배분 및 자원 추적성을 위해 Cloud Pub/Sub 주제, Cloud Functions 및 클라우드 리소스 생성 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: 멀티 프로젝트 비용 차단 서킷 브레이커 아키텍처 표준 수립 및 정합성 검증
- **클라우드 개발 및 운영 실무자**: 예산 알림, Pub/Sub, Cloud Functions 파이프라인 상태 신속 점검
- **보안 및 비용 거버넌스 담당자**: 최소 권한 원칙(`roles/billing.viewer`, `roles/billing.costsManager`, `roles/cloudfunctions.developer`, `roles/pubsub.admin`) 준수 및 API 비용 급증 방어

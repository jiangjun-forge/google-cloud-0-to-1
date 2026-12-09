<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Cloud Run Compute CUD 약정 할인 최적화 및 권장 엔진 과소 약정 분석 (As of 2026-10-17)

## 1. 배경 및 목적
서버리스 Cloud Run 환경에서 자동 스케일링 특성으로 인해 GCP 콘솔 추천 엔진이 초래하는 과소 약정(Under-commitment) 트랩을 분석하고, 3개월 시계열 최저 바닥선(Trough) 기반의 최적 Compute Flexible CUD 약정액과 사전 리소스 최적화 가이드를 처방한다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`cloud-run-cud-optimizer`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements, 1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 분석 파라미터 자동 확정** | CLI 인자, `.env`, `gcloud config` 활성 설정 순으로 프로젝트, 결제 계정, 분석 기간(`--lookback-days`) 및 안전 마진(`--safety-margin`)을 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **Cloud Run 사전 인프라 최적화 상태 진단** | 약정 구매 전 불필요한 고정비 약정을 방지하기 위해 Cloud Run의 CPU 상시 할당, 유휴 `min-instances`, 동시성(`concurrency`) 설정 낭비를 사전 식별하여야 한다. | 필수 (P0) |
| **BR-03** | **최저 바닥선(Trough) 기반 최적 Flexible CUD 약정액 산출** | 90일 시계열 최저 바닥선(Trough)과 안전 마진 계수(기본 `0.85`)를 기반으로 콘솔 추천액 대비 실질 권장 약정액과 1년/3년 순 절감액을 산출하여야 한다. | 필수 (P0) |
| **BR-04** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 GCP 결제 API 조회나 변경 발생 전 `--dry-run` 플래그로 시계열 약정 산출 로직을 1초 내에 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-05** | **마크다운 진단 리포트(`report.md`) 및 결제 콘솔 가이드 생성** | 운영 및 FinOps 담당자가 즉시 검토할 수 있도록 비교 분석 표와 결제 콘솔 Bare URL을 포함한 `report.md`를 자동 생성하여야 한다. | 권장 (P1) |
| **BR-06** | **자동화 FinOps 파이프라인 연계용 JSON 출력** | `--json` 플래그 실행 시 시간당 지출, 권장 약정액 및 절감액 필드를 유효한 JSON 구조로 표준 출력하여야 한다. | 권장 (P1) |
| **BR-07** | **사내 거버넌스 4대 표준 리소스 라벨링 준수** | Cloud Run 서비스 배포 및 최적화 가이드에서 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=cloud-run-cud-optimizer`, `env=sample`, `created-by=customer-engineer`)을 누락 없이 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/billing.viewer, roles/monitoring.viewer, roles/run.viewer`) 준수 및 리소스 과금 누수 예방

<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): FCM 대량 푸시 쿼터 고갈 방어 및 429 쓰로틀링 복원력 진단 (As of 2026-10-17)

## 1. 배경 및 목적
모바일 앱 대규모 마케팅이나 긴급 공지 발송 시 FCM(Firebase Cloud Messaging) HTTP v1 API의 다운스트림 메시지 할당량 초과로 발생하는 429 Quota Exceeded 쓰로틀링과 메시지 유실을 진단하고, 사전 쿼터 증설 및 토큰 버킷 속도 제한, Full Jitter 지수 백오프 복원력 패턴을 처방한다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`fcm-push-quota-guard`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements, 1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 발송 파라미터 확정** | CLI 인자, `.env`, `gcloud config` 활성 설정 순으로 프로젝트 ID, 피크 분당 발송량(`--peak-msg-per-min`) 및 할당량(`--quota-limit-per-min`)을 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **FCM 다운스트림 쿼터 소진율 및 4대 복원력 진단** | 분당 다운스트림 할당량 대비 피크 발송량 소진율과 속도 제한, Full Jitter 지수 백오프, 토픽 팬아웃 4대 복원력 항목을 평가해 위험 등급을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 FCM 또는 Cloud Monitoring API 호출 전 `--dry-run` 플래그로 진단 로직을 1초 내에 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-04** | **할당량 증설 가이드 및 복원력 코드 처방 제공** | Google Cloud 할당량 콘솔 Bare URL과 토큰 버킷 속도 제한기, Full Jitter 지수 백오프 표준 코드 템플릿을 제시하여야 한다. | 필수 (P0) |
| **BR-05** | **마크다운 진단 리포트(`report.md`) 자동 생성** | 운영 및 모바일 백엔드 팀이 즉시 공유할 수 있도록 표준 마크다운 리포트(`report.md`)를 스크립트 경로에 자동 생성 및 덮어써야 한다. | 권장 (P1) |
| **BR-06** | **자동화 파이프라인 연계용 JSON 구조화 출력** | `--json` 플래그 실행 시 진단 상태 및 4대 복원력 항목을 유효한 JSON 형식으로 표준 출력하여야 한다. | 권장 (P1) |
| **BR-07** | **사내 거버넌스 4대 표준 리소스 라벨링 준수** | FCM 발송 백엔드 및 Cloud Monitoring 알림 정책 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=fcm-push-quota-guard`, `env=sample`, `created-by=customer-engineer`)을 누락 없이 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/monitoring.viewer, roles/serviceusage.quotaAdmin, roles/serviceusage.serviceUsageViewer`) 준수 및 리소스 과금 누수 예방

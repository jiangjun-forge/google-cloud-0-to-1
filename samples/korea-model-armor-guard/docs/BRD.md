<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): 서울 리전 Model Armor 기능 제약 및 한국형 가드레일 하이브리드 보완 진단기 (korea-model-armor-guard)

## 1. 배경 및 목적
대한민국 서울 리전(asia-northeast3) 환경에서 Model Armor 템플릿의 리전 미지원 필터(프롬프트 인젝션, 악성 URL, RAI)로 인한 보안 사각지대와 데이터 국외 이전 규제 위반 위험을 1분 만에 자동 진단하고, 한국형 개인 정보(Korea-specific InfoTypes) 및 로컬 하이브리드 가드레일 파이프라인 처방을 제공하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`korea-model-armor-guard`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 템플릿 자동 탐지** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 대상 프로젝트, 서울 리전(`asia-northeast3`) 및 Model Armor 템플릿 대상을 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **서울 리전 미지원 필터 및 한국형 6대 민감 정보 정밀 진단** | 서울 리전 Model Armor 템플릿의 미지원 필터(프롬프트 인젝션, 악성 URL, RAI) 활성화 여부와 한국형 6대 InfoTypes 포함 상태를 점검하여 `HEALTHY`, `WARN`, `CRITICAL` 등급을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 Model Armor 및 Sensitive Data Protection 조회 없이 `--dry-run` 모드로 3종 모의 템플릿 진단 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **온소일 하이브리드 가드레일 처방 및 표준 리포트 생성** | 보안 실무자가 즉시 적용할 수 있는 온소일(On-Soil) 로컬 살균 패턴, CLI 복구 명령어, 콘솔 조치 URL 및 표준 리포트(`report.md`)를 자동 생성하여야 한다. | 필수 (P0) |
| **BR-05** | **사내 거버넌스 4대 필수 라벨링 준수** | Model Armor 템플릿 및 Sensitive Data Protection 리소스 프로비저닝 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: 서울 리전 엄격 데이터 레지던시(Strict DRZ) 및 하이브리드 가드레일 표준 수립
- **클라우드 개발 및 운영 실무자**: Model Armor 템플릿 미지원 필터 및 한국형 개인 정보 마스킹 상태 신속 점검
- **보안 및 비용 거버넌스 담당자**: 최소 읽기 권한(`roles/dlp.reader`, `roles/modelarmor.viewer`) 준수 및 국외 이전 규제 방어

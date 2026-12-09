<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): 서비스 계정 유출 긴급 대응 및 감사 로그 역추적기 (service-account-leak-investigator)

## 1. 배경 및 목적
유출된 서비스 계정 키의 악용 이력을 Cloud Audit Logs로 전수 추적하고, 위험 키 비활성화 및 Workload Identity Federation 전환을 지원하는 보안 긴급 대응 진단 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`service-account-leak-investigator`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 조사 대상 계정 자동 탐지** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 대상 프로젝트, 유출 의심 서비스 계정 이메일 및 역추적 기간(`LOOKBACK_DAYS`)을 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **활성 키 및 Cloud Audit Logs 고위험 행위 역추적** | 대상 서비스 계정의 활성 사용자 관리 키 목록과 Cloud Audit Logs 호출 이력(출발지 IP, 대상 서비스, 메서드)을 분석하여 `HIGH`, `MEDIUM`, `LOW` 침해 위험 등급을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 Cloud IAM 및 Cloud Logging 조회 없이 `--dry-run` 모드로 내장 모의 침해 타임라인(HIGH 3건)과 대응 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **긴급 키 비활성화/삭제 및 WIF 전환 가이드 제공** | 보안 담당자가 검토 후 즉시 집행할 수 있는 `keys disable` -> `keys delete` 2단계 격리 명령, Workload Identity Federation(WIF) 전환 절차 및 콘솔 URL을 제시하여야 한다. | 필수 (P0) |
| **BR-05** | **표준 마크다운 리포트(`report.md`) 자동 생성 및 덮어쓰기** | 활성 키 현황, 위험 활동 타임라인 및 긴급 대응 처방을 사내 공유 및 침해 사고 보고용 표준 리포트(`report.md`)로 자동 기록 및 갱신하여야 한다. | 필수 (P0) |
| **BR-06** | **사내 거버넌스 4대 필수 라벨링 준수** | 서비스 계정 대체 인프라 및 WIF 연동 리소스 프로비저닝 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: 키리스(Keyless) Workload Identity Federation 전환 및 조직 정책 표준 수립
- **클라우드 개발 및 운영 실무자**: 유출 의심 서비스 계정 활성 키 현황 및 연계 서비스 영향 범위 신속 점검
- **보안 및 비용 거버넌스 담당자**: 최소 읽기 권한(`roles/iam.securityReviewer`, `roles/logging.viewer`) 기반 비파괴 침해 포렌식 수행

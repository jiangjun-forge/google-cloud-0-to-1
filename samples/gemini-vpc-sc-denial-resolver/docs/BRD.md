<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Gemini VPC Service Controls 차단 감사 추적 및 처방 (`gemini-vpc-sc-denial-resolver`)

## 1. 배경 및 목적
Gemini 및 Vertex AI API 호출 시 발생하는 VPC Service Controls(VPC-SC) 보안 경계 차단(Perimeter Denial) 에러를 감사 로그에서 역추적하고 **거부 사유 코드별 근본 원인 분석 및 네트워크 수신 허용 규칙을 1분 만에 처방**하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gemini-vpc-sc-denial-resolver`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 감사 조회 범위 확정** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 대상 프로젝트, 최근 조회 기간(`DAYS`), 최대 출력 건수(`LIMIT_COUNT`)를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **VPC-SC 정책 감사 로그 역추적 및 사유 판정** | Cloud Logging 정책 감사 로그(`cloudaudit.googleapis.com/policy`)에서 거부 UUID, 호출 주체, 대상 서비스 및 거부 사유 코드(`NO_MATCHING_INGRESS_POLICY` 등)를 자동 추출하여 근본 원인을 판정하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 Cloud Logging 조회 권한 없이도 `--dry-run` 모드로 내장 모의 거부 사례와 처방 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **수신 허용 규칙 처방 및 표준 리포트 생성** | 보안 담당자가 즉시 검토 및 적용할 수 있는 `gcloud access-context-manager` 수신 규칙 명령, 문제 해결사 콘솔 URL 및 복습용 표준 리포트(`report.md`)를 자동 생성하여야 한다. | 필수 (P0) |
| **BR-05** | **사내 거버넌스 4대 필수 라벨링 준수** | 연관 클라우드 인프라 자원 배포 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: VPC Service Controls 보안 경계 및 Ingress/Bridge 정책 표준 수립
- **클라우드 개발 및 운영 실무자**: Gemini/Vertex AI API 403 경계 차단 장애 원인 신속 식별
- **보안 및 비용 거버넌스 담당자**: 최소 읽기 권한(`roles/logging.viewer`, `roles/iam.securityViewer`) 준수 및 경계 정책 감사

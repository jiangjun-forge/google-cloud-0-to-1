<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): GCP IAM 권한 거부(403) 감사 역추적 및 원클릭 복구 (iam-permission-resolver)

## 1. 배경 및 목적
GCP 클라우드 환경에서 발생하는 403 권한 거부(Permission Denied) 실패 이벤트를 감사 로그에서 정밀 역추적하고, **서비스별 최소 권한(Least Privilege) IAM 역할 및 즉시 복구 가능한 gcloud 명령어를 1분 만에 자동 처방**하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`iam-permission-resolver`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 감사 조회 범위 확정** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 대상 프로젝트, 조회 기간(`DAYS`), 최대 출력 건수(`LIMIT_COUNT`)를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **403 권한 거부 감사 로그 역추적 및 최소 권한 매핑** | Cloud Logging 데이터 액세스 감사 로그(`protoPayload.status.code=7`)에서 실패 계정, 대상 서비스, 실패 메서드를 추출하여 과다 권한(`roles/editor`, `roles/owner`) 대신 최소 권한 IAM 역할을 매핑하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 Cloud Logging 조회 권한 없이 `--dry-run` 모드로 내장 모의 403 실패 3건과 최소 권한 처방 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **원클릭 복구 명령 및 표준 리포트 생성** | 보안 및 운영 실무자가 검토 후 즉시 적용할 수 있는 `gcloud projects add-iam-policy-binding` 명령어, IAM 콘솔 URL 및 복습용 표준 리포트(`report.md`)를 자동 생성하여야 한다. | 필수 (P0) |
| **BR-05** | **사내 거버넌스 4대 필수 라벨링 준수** | 연계 리소스 및 서비스 계정 프로비저닝 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: 멀티 프로젝트 최소 권한(Least Privilege) IAM 표준 수립
- **클라우드 개발 및 운영 실무자**: 서비스 계정 및 개발자 403 권한 거부 장애 원인 신속 식별
- **보안 및 비용 거버넌스 담당자**: 읽기 전용 감사(`roles/logging.viewer`)와 승인 기반 바인딩(`roles/resourcemanager.projectIamAdmin`) 권한 분리 준수

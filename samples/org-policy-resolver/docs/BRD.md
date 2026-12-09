<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): GCP 조직 정책(Organization Policy) 위반 감사 역추적 및 복구 (org-policy-resolver)

## 1. 배경 및 목적
GCP 환경에서 자원 생성 또는 권한 변경 시 발생하는 조직 정책 제약 조건(Constraints) 위반 에러를 감사 로그에서 역추적하고, **위반된 제약 조건 ID와 즉시 복구/우회 가능한 gcloud 명령어를 1분 만에 자동 처방**하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`org-policy-resolver`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 감사 조회 범위 확정** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 대상 프로젝트, 조회 기간(`DAYS`), 최대 출력 건수(`LIMIT_COUNT`)를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **활동 감사 로그 Code 9 역추적 및 제약 조건 추출** | Cloud Logging 활동 감사 로그(`cloudaudit.googleapis.com/activity`, `status.code=9`)에서 위반된 조직 정책 제약 조건 ID(`constraints/...`)를 정규 표현식으로 자동 추출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 Cloud Logging 조회 없이 `--dry-run` 모드로 내장 모의 위반 로그 3건과 복구 처방 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **프로젝트 예외 복구 명령 및 콘솔 조치 가이드 제공** | 관리자가 검토 후 즉시 적용할 수 있는 `gcloud resource-manager org-policies disable-enforce` 명령, 대안 가이드(WIF 등) 및 콘솔 조치 URL을 제시하여야 한다. | 필수 (P0) |
| **BR-05** | **표준 마크다운 리포트(`report.md`) 자동 생성 및 덮어쓰기** | 진단 결과와 복구 명령어를 사내 공유 및 감사 증적용 표준 마크다운 리포트(`report.md`)로 자동 기록 및 갱신하여야 한다. | 필수 (P0) |
| **BR-06** | **사내 거버넌스 4대 필수 라벨링 준수** | 조직 정책 예외 대상 리소스 프로비저닝 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: 조직 정책 제약 조건 표준 및 프로젝트 단위 예외 거버넌스 수립
- **클라우드 개발 및 운영 실무자**: 자원 생성 차단(Code 9) 원인 제약 조건 신속 역추적
- **보안 및 비용 거버넌스 담당자**: 읽기 전용 감사(`roles/logging.viewer`)와 승인 기반 정책 변경(`roles/orgpolicy.policyAdmin`) 권한 분리 준수

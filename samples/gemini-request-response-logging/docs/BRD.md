<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Gemini API 요청 및 응답 BigQuery 자동 로깅 (`gemini-request-response-logging`)

## 1. 배경 및 목적
별도의 복잡한 엔드포인트 프록시 서버 구축 없이, Gemini 파운데이션 모델 자체의 설정을 통해 **모든 프롬프트 요청 및 응답 데이터를 BigQuery로 자동 내보내고 사용자별 토큰 소비량을 1분 만에 분석**하는 가이드다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gemini-request-response-logging`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 대상 리소스 자동 탐지** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 프로젝트, Vertex AI 리전, 대상 모델 및 BigQuery 로그 데이터셋을 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **BigQuery 데이터셋 및 Vertex AI 로깅 정밀 진단** | 대상 BigQuery 데이터셋 상태, Vertex AI API 활성화 여부 및 요청/응답 내장 로깅 구성을 자동 점검하여 정상(`PASS`), 주의(`WARN`), 위험(`FAIL`) 등급을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 Google Cloud 과금 및 추론 호출 발생 전 `--dry-run` 모드로 사용자별 토큰 집계 표와 표준 SQL을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **표준 분석 SQL, 조치 가이드 및 리포트 생성** | 운영 실무자가 즉시 활용할 수 있는 BigQuery 토큰 정산 SQL, 콘솔 조치 경로, 정리 절차 및 복습용 표준 리포트(`report.md`)를 자동 생성하여야 한다. | 필수 (P0) |
| **BR-05** | **사내 거버넌스 4대 필수 라벨링 준수** | BigQuery 데이터셋 등 GCP 자원 생성 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: 무프록시(Proxy-less) AI 요청/응답 로깅 아키텍처 표준 수립 및 정합성 검증
- **클라우드 개발 및 운영 실무자**: Vertex AI 파운데이션 모델 로깅 설정 및 BigQuery 적재 상태 신속 점검
- **보안 및 비용 거버넌스 담당자**: 최소 권한 원칙(`roles/aiplatform.user`, `roles/bigquery.dataEditor`) 준수 및 사용자별 토큰 비용 추적

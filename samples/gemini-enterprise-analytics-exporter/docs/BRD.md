<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Gemini Enterprise 사용자 채택률 분석 및 유휴 라이선스 회수 진단기 (`gemini-enterprise-analytics-exporter`)

## 1. 배경 및 목적
전사 배포된 Gemini Enterprise 라이선스의 부서 및 사용자별 실제 활성도 지표를 추출하여 BigQuery 적재 스키마로 가공하고 미사용 유휴 라이선스 회수 대상을 1분 만에 분석하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gemini-enterprise-analytics-exporter`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 분석 파라미터 자동 탐지** | CLI 인자(`--threshold-days`, `--seat-cost`, `--dataset`, `--table`), `.env`, `gcloud config` 순으로 대상 프로젝트와 분석 파라미터를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **사용자별 활동 등급 분류 및 유휴 라이선스 회수 산출** | 감사 로그를 집계해 사용자별 활동 등급(`High`, `Moderate`, `Low`, `Dormant`)을 분류하고 미사용 임계 일수 초과 계정 및 월간 절감액을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **BigQuery 파티셔닝 및 클러스터링 적재 DDL 합성** | `DATE(snapshot_timestamp)` 파티셔닝과 `department, activity_tier` 클러스터링이 적용된 표준 BigQuery 테이블 DDL을 자동 생성하여야 한다. | 필수 (P0) |
| **BR-04** | **가상 실행(`--dry-run`) 기반 무과금 사전 검증** | 외부 API 호출 없이 부서별 시뮬레이션 데이터로 채택률 분석과 비용 절감 산출을 1초 이내에 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-05** | **자동화 파이프라인 연계용 JSON 구조화 출력** | `--json` 플래그 지정 시 부서별 채택률, 유휴 회수 대상 및 절감액 요약을 유효한 JSON 포맷으로 표준 출력하여야 한다. | 필수 (P0) |
| **BR-06** | **라이선스 회수 콘솔 가이드 및 `report.md` 생성** | Google Workspace 관리 콘솔 URL(Bare URL), 회수 명령어 가이드 및 전사 FinOps 분석 표를 `report.md`로 자동 기록하여야 한다. | 필수 (P0) |
| **BR-07** | **BigQuery 데이터세트 4대 표준 라벨링 준수** | BigQuery 데이터세트 및 `bq mk` 생성 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-analytics-exporter`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/bigquery.dataEditor, roles/bigquery.jobUser`) 준수 및 리소스 과금 누수 예방

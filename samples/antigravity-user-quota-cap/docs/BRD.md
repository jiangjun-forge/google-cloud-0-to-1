<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Antigravity 사용자별 사용량 모니터링 및 쿼터 캡 진단기

## 1. 비즈니스 배경 및 문제 정의
Google Antigravity(데스크톱, CLI, IDE 확장 프로그램)를 전사 도입한 기업에서 개발자들의 프롬프트 및 코드 자동완성 트래픽이 증가함에 따라, 특정 헤비 유저의 과도한 토큰 소모로 인해 조직 전체의 풀링 쿼터가 조기 소진되거나 예산이 초과되는 위험이 발생한다.

현재 Google Cloud 콘솔은 프로젝트 단위 총량 모니터링만 기본 제공하며 개발자 개인별 사용량 제한(Per-user Quota Cap) 기능을 직접 제공하지 않는다. 따라서 인프라 및 FinOps 관리자가 사용자별 토큰 소비량을 실시간으로 파악하고, 일일 임계치를 초과한 사용자를 식별하여 안전하게 통제할 수 있는 자동화 진단 체계가 필수적이다.

---

## 2. 비즈니스 요구 사항 목록 (1 BR = 1 Atomic Concern)

### BR-01: 사용자별 토큰 및 요청 사용량 집계
- Cloud Logging의 `businessaicode.googleapis.com/inference_response` 원천 로그에서 개발자 계정(`user:`)별 총 토큰(Prompt + Candidate), 요청 수, 사용 클라이언트(VS Code, JetBrains, CLI) 현황을 산출해야 한다.

### BR-02: 기간별 쿼터 캡(Cap) 초과자 식별
- 관리자가 지정한 집계 기간(`daily`, `weekly`, `monthly`)과 토큰/요청 수 상한(예: 일일 5,000,000 토큰, 1,000회 요청)을 기준으로 임계치 초과 사용자를 즉시 식별해야 한다.

### BR-03: IAM 바인딩 기반 통제 가능 여부 분류
- 프로젝트 IAM 정책 바인딩을 분석하여 개별 사용자 직접 바인딩(`ENFORCEABLE_ALLOWED`)과 그룹/도메인/상속 권한(`NOT_ENFORCEABLE`)을 사전 구분하고 통제 가능 비율(Coverage Ratio)을 도출해야 한다.

### BR-04: 조건부 만료 IAM 마커 역할 기반 차단 처방 제시
- 캡 초과자에 대해 프로젝트 IAM 레벨에서 차단 마커 역할(`CustomAntigravityCapBlocked`)을 부여하고 익일 자정(`00:00 UTC`) 자동 만료 조건식을 결합한 구체적 복구 처방 명령어를 제시해야 한다.

### BR-05: 전사 Log Analytics SQL 및 정기 자동화 배치 아키텍처 가이드 제공
- 대규모 조직의 정기 15분 주기 자동 차단 및 복구 배치 구축을 위해 BigQuery Linked Dataset 표준 집계 SQL과 Cloud Scheduler 및 Cloud Run 잡 연계 아키텍처 가이드를 제공해야 한다.

### BR-06: 마크다운 진단 리포트(`report.md`) 자동 생성
- 진단 실행 결과를 사내 공유 및 복습에 즉시 활용할 수 있도록 표준 마크다운 리포트(`report.md`)로 자동 생성 및 갱신해야 한다.

### BR-07: 자동화 파이프라인 연계용 JSON 구조화 출력
- 사내 모니터링 및 FinOps 자동화 파이프라인과 연동할 수 있도록 `--json` 플래그 실행 시 기계 판독 가능한 JSON 구조화 출력을 제공해야 한다.

### BR-08: 사내 거버넌스 4대 표준 리소스 라벨링 준수
- Cloud Scheduler 및 Cloud Run 잡 등 정기 배치 자동화 리소스 구성 시 `managed-by`, `scenario`, `env`, `created-by` 4대 표준 라벨을 필수로 부여해야 한다.

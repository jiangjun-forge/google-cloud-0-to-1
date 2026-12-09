<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# Gemini Enterprise 어드민 거버넌스 모듈 비즈니스 요구 사항 명세서 (BRD)

본 문서는 사내 IT 어드민 및 클라우드 인프라 운영팀이 Gemini Enterprise app의 **벌크 생성 배치(`batch-id`) 승인 및 회수, 미사용 에이전트 및 스킬 ROI 감사, 실시간 커넥터 동기화 헬스체크, 사용량 BigQuery 텔레메트리 분석**을 통합 수행할 수 있도록 지원하는 사내 어드민 거버넌스 모듈의 비즈니스 요구 사항 명세서(BRD)다.

---

## 1. 추진 배경 및 비즈니스 동기

1. **벌크 팩토리 시대의 배치(`batch-id`) 거버넌스 및 스프롤(Sprawl) 통제**:
   - 벌크 팩토리를 통해 한 번에 10~30개씩 에이전트와 스킬이 생성됨에 따라, `PRIVATE` 초안 배치(`bulk-YYYYMMDD-HHMMSS`)를 일괄 검증한 뒤 `ALL_USERS`로 승격하거나 테스트 배치를 원클릭 회수하는 통제 게이트가 필수적이다.
   - 배포 후 30일/60일간 실제 호출이 없는 좀비 에이전트와 스킬을 식별해 실사용 ROI 기반으로 정리(`DISABLED`/`DELETE`)해야 한다.
2. **실시간 커넥터 동기화 및 ACL 헬스체크**:
   - 다양한 3P SaaS 커넥터(`OneDrive`, `Jira`, `Confluence` 등)가 연동된 뒤, OAuth 토큰 만료, 동기화 실패, 색인 지연 상태를 한눈에 진단할 수 있어야 한다.
3. **복잡한 Cloud Logging 검색 부담 없는 BigQuery 사용량 분석**:
   - 부서별/계정별 토큰 소비량 톱 10, 429 할당량 초과 피크, 미사용 계정 분석을 정제된 BigQuery SQL 팩과 로그 싱크로 즉시 제공해야 한다.

---

## 2. 핵심 비즈니스 요구 사항 목록 (1 BR = 1 Atomic Concern)

| 요구 사항 ID | 구분 | 핵심 비즈니스 목표 및 요구 명세 |
| :--- | :--- | :--- |
| **BR-01** | 벌크 배치(`batch-id`) 일괄 검증, 승격 및 회수 | `PRIVATE` 초안 배치(`bulk-*`) 단위로 에이전트 및 스킬을 조회하고, 일괄 전사 공개(`ALL_USERS`), 선별 비공개(`PRIVATE`) 또는 원클릭 배치 회수(`--cleanup-batch`)를 수행할 수 있어야 한다. |
| **BR-02** | 에이전트, 스킬 및 커넥터 통합 현황/헬스체크 | 사내 GE App에 등록된 전체 에이전트, 스킬, Data Store 및 커넥터의 동기화 상태와 토큰/색인 이상 여부를 실시간 조회해 표로 반환해야 한다. |
| **BR-03** | 활성 사용자 및 30/60일 미사용 ROI 감사 SQL | 부서별 활성 사용자(DAU/MAU) 지표를 분석하고 벌크 생성 후 30일/60일 이상 호출 0건인 좀비 에이전트 및 스킬을 식별하는 BigQuery SQL을 제공해야 한다. |
| **BR-04** | 토큰 소비 톱 10 및 429 쓰로틀링 역추적 SQL | 부서별/계정별 토큰 소비 톱 10 집계 및 429 할당량 초과 에러 발생 시간대 역추적 BigQuery SQL 팩을 제공해야 한다. |
| **BR-05** | 에이전트 배치 상태/공유 범위 제어 및 삭제 | 테스트/방치 에이전트를 키워드, 배치 ID, 상태, 공유 범위로 필터링하고 일괄 비활성화(`DISABLED`), 공유 범위 변경(`ALL_USERS`/`PRIVATE`), 정리 삭제를 수행해야 한다. |
| **BR-06** | 원클릭 로그 싱크 및 콘솔 딥링크 | Cloud Logging 감사 로그를 BigQuery로 라우팅하는 로그 싱크 구성 스크립트와 GCP 콘솔 GE Admin 딥링크를 안내해야 한다. |
| **BR-07** | 표준 리소스 라벨링 적용 의무화 | 사내 거버넌스, FinOps 비용 배분 및 자원 추적성을 위해 리소스 생성 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여야 한다. |
| **BR-08** | 에어갭 및 오프라인 환경 회복 탄력성 확보 | 외부 연결 제한 환경에서도 타임아웃(2.0초 이내)과 결정론적 폴백을 적용해 중단 없이 진단 리포트(`report.md`)를 생성하여야 한다. |

---

## 3. 기대 효과 및 비즈니스 KPI

1. **대량 생성 환경의 안전한 통제**: 배치 단위 승격/회수 게이트를 통해 벌크 생성 시에도 좀비 에이전트 난립을 원천 차단한다.
2. **커넥터 및 사용량 가시성 확보**: 커넥터 동기화 헬스체크와 BigQuery SQL 팩으로 운영 장애 및 비용 누수를 조기에 탐지한다.
3. **감사 로그 분석 공수 절감**: 수동 콘솔 검색 및 LogQL 작성 시간을 대폭 단축한다.

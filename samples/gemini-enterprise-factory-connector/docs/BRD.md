<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# Gemini Enterprise 실시간 데이터 커넥터 리졸버 비즈니스 요구 사항 명세서 (BRD)

본 문서는 정적 카탈로그에 의존하지 않고, 사용자가 대화형 또는 CLI(`--connector "OneDrive"`)로 원하는 외부 시스템 명칭을 입력하면 **실시간 Google Cloud 공식 커넥터 튜토리얼 및 API 스펙을 검색 및 파싱**한 뒤, 대상 GCP 프로젝트의 Gemini Enterprise app에 실제 Data Store 및 Data Connector를 대화형으로 연동해 주는 실시간 커넥터 리졸버의 비즈니스 요구 사항 명세서(BRD)다.

---

## 1. 추진 배경 및 비즈니스 동기

1. **정적 카탈로그 기반 스캐폴더의 한계 극복**:
   - 기존 14대 정적 `catalog.yaml` 방식은 목록에 없는 신규 SaaS(예: `OneDrive`, `Notion`, `Box`, `SAP` 변형 등)나 최신 API 스펙 변경에 즉각 대응하지 못한다.
   - 사용자가 원하는 커넥터 이름만 말하면 실시간 웹 검색으로 최신 공식 가이드를 찾아 스키마와 인증 절차를 자동 조립해야 한다.
2. **가이드 생성에서 실제 GCP 프로젝트 실연동으로의 진화**:
   - 단순 JSON 매니페스트 출력에 그치지 않고, 대화형으로 필수 인증 파라미터(테넌트 ID, OAuth 클라이언트, 엔드포인트 등)를 수집한 뒤 대상 GCP 프로젝트에 `DataStore`와 `DataConnector`를 실제로 생성 및 엔진 바인딩까지 완결한다.
3. **접근 제어 목록(ACL) 동기화 및 검색 범위 정합성 확보**:
   - 원본 시스템의 문서별 열람 권한(Document-level ACL)과 Cloud Identity 매핑을 함께 구성하여 비인가 사용자에게 비공개 문서가 노출되는 사고를 차단한다.

---

## 2. 핵심 비즈니스 요구 사항 목록 (1 BR = 1 Atomic Concern)

| 요구 사항 ID | 구분 | 핵심 비즈니스 목표 및 요구 명세 |
| :--- | :--- | :--- |
| **BR-01** | Zero-Catalog 실시간 커넥터 튜토리얼 검색 | 정적 카탈로그 없이 사용자가 입력한 커넥터명(`--connector "OneDrive"` 등)을 기준으로 실시간 Google Search Grounding을 수행해 공식 Google Cloud Discovery Engine 커넥터 가이드와 필수 파라미터를 도출해야 한다. |
| **BR-02** | 대화형 인증/파라미터 수집 및 검증 | 검색된 공식 가이드를 바탕으로 OAuth 2.0, Entra ID, API 토큰 등 커넥터별 필수 입력 항목을 대화형으로 안내 및 수집하고 누락 여부를 검증해야 한다. |
| **BR-03** | 대상 GCP 프로젝트 실연동 (Data Store & Connector 생성) | 수집된 파라미터와 ADC/대행 서비스 계정을 통해 대상 GCP 프로젝트(`PROJECT_ID`, `GE_APP_ID`)에 Discovery Engine `DataStore` 및 `DataConnector`를 실제 생성(또는 `--apply` 실행)하고 GE App 엔진에 직결 바인딩해야 한다. |
| **BR-04** | 문서 레벨 ACL 및 사용자 매핑 가이드 | 원본 시스템의 권한 체계가 유지되도록 문서 레벨 접근 제어(Document-level ACL) 및 Cloud Identity 계정 매핑 설정을 자동 포함해야 한다. |
| **BR-05** | 동기화 주기 및 증분 색인 스케줄링 | 데이터 변경 빈도에 따른 정기/증분 동기화 스케줄을 구성하고 초기 색인 상태를 점검해야 한다. |
| **BR-06** | 표준 라벨링 및 API 정합성 검증 | 생성되는 커넥터 및 Data Store 리소스에 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 주입하고 Discovery Engine API 활성화 상태를 사전 진단해야 한다. |
| **BR-07** | 다중 인스턴스 지원 및 식별자 충돌 방어 | 동일 커넥터 유형(예: 부서별 OneDrive/Jira)의 다중 인스턴스 생성을 허용하되, 동일 `DataStore ID` 덮어쓰기는 고유 접미사로 방어해야 한다. |
| **BR-08** | 폐쇄망 및 외부 검색 장애 회복 탄력성 | 외부 웹 검색이 제한되는 폐쇄망이나 네트워크 장애 시에도 2.0초 타임아웃과 결정론적 폴백 가이드를 적용해 중단 없이 동작해야 한다. |

---

## 3. 기대 효과 및 비즈니스 KPI

1. **신규 커넥터 대응 범위 무제한 확장**: 정적 카탈로그 관리 없이 어떤 3P SaaS 커넥터든 공식 문서를 실시간 탐색해 즉시 연동한다.
2. **연동 리드타임 단축**: 가이드 탐색부터 파라미터 입력, 대상 GCP 프로젝트 실연동까지 단일 대화형 흐름으로 단축한다.
3. **문서 열람 권한 정합성 유지**: ACL 동기화와 표준 라벨링을 강제하여 엔터프라이즈 보안 거버넌스를 준수한다.

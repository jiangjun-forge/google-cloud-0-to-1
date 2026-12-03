<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# Gemini Enterprise 실시간 데이터 커넥터 리졸버 기술 상세 설계서 (TDD)

본 문서는 정적 카탈로그 없이 사용자가 입력한 커넥터 명칭(`--connector "OneDrive"` 등)을 기반으로 실시간 Google Cloud 공식 커넥터 가이드와 스키마를 검색·파싱하고, 대화형 파라미터 수집 후 대상 GCP 프로젝트의 Gemini Enterprise app에 실제 Data Store와 Data Connector를 연동하는 실시간 커넥터 리졸버의 기술 상세 설계서다.

---

## 1. 시스템 아키텍처 및 런타임 상호작용 시퀀스

```mermaid
sequenceDiagram
    actor Arch as 아키텍트 / 데이터 엔지니어
    participant Resolver as Live Connector Resolver (diagnose.py / Agent Engine)
    participant Web as Google Search Grounding (Gemini Flash)
    participant DiscEng as Discovery Engine REST API (대상 GCP 프로젝트)

    Arch->>Resolver: --connector "OneDrive" (또는 대화형 입력)
    Resolver->>Web: 공식 Google Cloud OneDrive 커넥터 튜토리얼 및 스키마 검색
    Web-->>Resolver: 인증 방식(Entra ID OAuth), 필수 파라미터, ACL 매핑 규칙 반환
    Resolver->>Arch: 필수 파라미터(Tenant ID, Client ID 등) 대화형 확인 및 수집
    Arch-->>Resolver: 파라미터 입력 및 실연동 승인 (--apply)

    rect rgb(240, 255, 245)
    note right of Resolver: 대상 GCP 프로젝트 Data Store 및 Connector 실연동
    Resolver->>DiscEng: POST /dataStores (DataStore 생성, 4대 표준 라벨 포함)
    DiscEng-->>Resolver: DataStore ID 반환
    Resolver->>DiscEng: POST /dataConnector (수집된 인증 파라미터 및 ACL 동기화 설정)
    DiscEng-->>Resolver: DataConnector 활성화 완료
    Resolver->>DiscEng: POST /engines/{ge_app_id}:bindDataStore (GE App 바인딩)
    DiscEng-->>Resolver: 200 OK (연동 완료)
    end
```

---

## 2. 요구 사항 추적성 매핑 (Traceability Matrix)

| 비즈니스 요구 사항 (BRD) | 기능적 기술 요구 사항 (FR) | 비기능적 기술 요구 사항 (NFR) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (Zero-Catalog 실시간 가이드 검색) | **FR-01** (`--connector` 기반 Google Search Grounding 검색) | **NFR-01** (순수 Python 단일 실행) | `diagnose.py` |
| **BR-02** (대화형 파라미터 수집 및 검증) | **FR-02** (인증 스키마 파싱 및 대화형 입력 검증기) | **NFR-02** (시크릿/PII 평문 비노출) | `diagnose.py` |
| **BR-03** (대상 GCP 프로젝트 실연동) | **FR-03** (Discovery Engine `DataStore`/`DataConnector` 생성 및 바인딩) | **NFR-03** (결정론적 가상 실행 보장) | `diagnose.py` |
| **BR-04** (문서 레벨 ACL 및 사용자 매핑) | **FR-04** (Document-level ACL 및 Identity Mapping 주입) | **NFR-02** | `diagnose.py` |
| **BR-05** (동기화 주기 및 증분 색인) | **FR-05** (정기/증분 동기화 스케줄 구성) | **NFR-01** | `diagnose.py` |
| **BR-06** (표준 라벨링 및 API 정합성) | **FR-06** (IAM 진단, 4대 표준 라벨 및 `report.md` 생성) | **NFR-02**, **NFR-03** | `diagnose.py`, `report.md` |
| **BR-07** (다중 인스턴스 및 충돌 방어) | **FR-07** (고유 접미사 기반 다중 DataStore ID 생성) | **NFR-03** | `diagnose.py` |
| **BR-08** (폐쇄망 및 외부 장애 회복 탄력성) | **FR-08** (2.0초 타임아웃 및 결정론적 폴백) | **NFR-04** (에어갭 무중단 보장) | `diagnose.py` |

---

## 3. 기능 기술 요구 사항 명세 (Functional Requirements)

### FR-01: Zero-Catalog 실시간 커넥터 튜토리얼 검색 (`--connector`)
- 정적 `catalog.yaml` 없이 사용자가 지정한 커넥터명(`--connector "OneDrive"`, `"Notion"`, `"Jira"` 등)으로 Gemini Flash (`gemini-4-hydrogen`, `global`) + Google Search Grounding을 호출해 최신 Google Cloud Discovery Engine 커넥터 가이드를 조회한다.

### FR-02: 인증 스키마 파싱 및 대화형 파라미터 수집
- 검색된 공식 가이드에서 인증 유형(OAuth 2.0, Entra ID Service Principal, API Token 등)과 필수 파라미터 목록을 추출하고, 대화형 터미널(`sys.stdin.isatty()`) 또는 `--params-json`으로 값을 수집한다.

### FR-03: 대상 GCP 프로젝트 실연동 (`--apply`)
- `--apply` 지정 시 대상 프로젝트(`PROJECT_ID`, `GE_APP_ID`)에 Discovery Engine `DataStore` 생성, `DataConnector` 구성, GE App 엔진 바인딩 API를 순차 호출한다 (미지정 시 안전하게 실행 명세 및 REST/CLI 명령만 생성).

### FR-04: 문서 레벨 ACL 및 계정 매핑
- `PUBLIC`, `GROUP_RESTRICTED`, `USER_RESTRICTED` 3단계 접근 격리 및 Cloud Identity 매핑 설정을 `DataConnector` 페이로드에 포함한다.

### FR-05: 동기화 주기 및 증분 색인 스케줄링
- 1시간 정기 증분 동기화 및 전체 재색인 주기를 매니페스트에 포함한다.

### FR-06: IAM 권한 진단 및 표준 리포트 생성
- `roles/discoveryengine.admin` 권한 및 `discoveryengine.googleapis.com` 활성화 상태를 점검하고, 4대 표준 라벨(`managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-connector,env=sample,created-by=customer-engineer`)을 반영한 `report.md`를 생성한다.

### FR-07: 다중 인스턴스 지원 및 식별자 충돌 방어
- 부서별 다중 인스턴스 연동을 허용하되, 동일 `DataStore ID` 충돌을 피하기 위해 고유 타임스탬프 접미사를 부여한다.

### FR-08: 폐쇄망 및 외부 검색 장애 회복 탄력성
- 외부 검색 및 API 호출에 2.0초~10.0초 타임아웃을 강제하고, `--dry-run` 또는 오프라인 환경에서는 내장 폴백 가이드를 즉시 제공한다.

---

## 4. 비기능 기술 요구 사항 명세 (Non-Functional Requirements)

- **NFR-01 (순수 Python 단일 실행)**: `python diagnose.py` 단일 명령으로 Linux/macOS/Windows에서 동작한다.
- **NFR-02 (시크릿 비노출 및 4대 라벨)**: 수집된 인증 시크릿은 `report.md`나 로그에 평문 기록하지 않고 `<REDACTED_SECRET>`로 마스킹한다.
- **NFR-03 (결정론적 가상 실행)**: `--dry-run` 모드에서는 `sample-project-id` 가명을 사용해 외부 API 호출 없이 전체 파이프라인을 시뮬레이션한다.
- **NFR-04 (에어갭 무중단 보장)**: 외부 검색 실패 시에도 타임아웃 방어 후 즉시 폴백 명세를 반환한다.

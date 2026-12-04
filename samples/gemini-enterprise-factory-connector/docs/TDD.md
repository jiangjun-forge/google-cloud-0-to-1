<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

> [!IMPORTANT]
> **구글 (Google LLC) 참조용 샘플 고지 사항**:
> 본 프로젝트의 모든 소스 코드와 문서는 Google LLC의 소유이며, Apache-2.0 라이선스에 따라 오직 **참조용 샘플 (Sample / Reference Only)** 목적으로만 제공된다. 프로덕션 환경에 그대로 사용할 수 없으며, 사전 통지 없이 언제든 내용이 수정, 변경 또는 삭제될 수 있다.

# 기술 상세 설계서 (TDD): Gemini Enterprise 실시간 데이터 커넥터 리졸버 (gemini-enterprise-factory-connector)

본 문서는 정적 카탈로그 없이 커넥터 명칭을 기반으로 Google Cloud 공식 커넥터 가이드와 스키마를 실시간 검색 및 파싱하고, 대상 GCP 프로젝트의 Gemini Enterprise app에 Data Store와 Data Connector를 연동하는 `gemini-enterprise-factory-connector`의 CLI 옵션, 환경 변수, 기능 구현 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 토폴로지와 시퀀스 및 비기능 거버넌스 규약은 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (BR-*) | SDD (NFR-*) | TDD (FR-*) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (Zero-Catalog 실시간 가이드 검색) | **NFR-01** (순수 Python 단일 실행) | **FR-01** (`--connector` 기반 Google Search Grounding 검색) | `diagnose.py` |
| **BR-02** (대화형 파라미터 수집 및 검증) | **NFR-02** (시크릿 및 PII 비노출) | **FR-02** (인증 스키마 파싱 및 대화형 입력 검증기) | `diagnose.py` |
| **BR-03** (대상 GCP 프로젝트 실연동) | **NFR-03** (결정론적 가상 실행) | **FR-03** (Discovery Engine `DataStore`/`DataConnector` 생성 및 바인딩) | `diagnose.py` |
| **BR-04** (문서 레벨 ACL 및 사용자 매핑) | **NFR-02** (시크릿 및 PII 비노출) | **FR-04** (Document-level ACL 및 Identity Mapping 주입) | `diagnose.py` |
| **BR-05** (동기화 주기 및 증분 색인) | **NFR-01** (순수 Python 단일 실행) | **FR-05** (정기 및 증분 동기화 스케줄 구성) | `diagnose.py` |
| **BR-06** (표준 라벨링 및 API 정합성) | **NFR-02**, **NFR-05** | **FR-06** (IAM 진단, 4대 표준 라벨 및 `report.md` 생성) | `diagnose.py`, `report.md` |
| **BR-07** (다중 인스턴스 및 충돌 방어) | **NFR-03** (결정론적 가상 실행) | **FR-07** (고유 접미사 기반 다중 DataStore ID 생성) | `diagnose.py` |
| **BR-08** (폐쇄망 및 외부 장애 회복 탄력성) | **NFR-04** (에어갭 무중단 보장) | **FR-08** (2.0초 타임아웃 및 결정론적 폴백) | `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 배포 없이 가상 실행 검증 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project` | `str` | 자동 감지 | Google Cloud 프로젝트 ID (미지정 시 자동 감지) |
| `--apply` | `bool` (플래그) | `False` | 대상 GCP 프로젝트에 실제 DataStore 생성 API 호출 |
| `--catalog` | `str` | `None` | 선언적 `catalog.yaml` 파일 경로 (지정 시 우선 로드) |
| `--chip` | `str` | `None` | 데이터 커넥터 번호(1~15) 또는 슬러그(예: `gw-groupware-doc`) |
| `--connector` | `str` | `""` | 실시간 연동할 커넥터 명칭 (예: `OneDrive`, `Notion`, `Jira`) |
| `--deploy-engine` | `bool` (플래그) | `False` | Agent Engine 프로비저닝 (기본 실행과 동일) |
| `--ge-app-id` | `str` | 자동 감지 | Gemini Enterprise App 인스턴스 ID |
| `--interactive` | `bool` (플래그) | `False` | 로컬 대화형 번호 선택기 가동 |
| `--location` | `str` | `global` | Discovery Engine 리전 |
| `--params-json` | `str` | `""` | 커넥터 인증 파라미터 JSON 문자열 (비대화형 연동용) |
| `--prompt` | `str` | `None` | 사용자 정의 시스템 연동 요구 사항 (자유 프롬프트) |
| `--sa` | `str` | 자동 감지 | 커넥터 실행 대행 서비스 계정 이메일 |
| `--scaffold` | `bool` (플래그) | `False` | 로컬 단일 커넥터 매니페스트 합성 보조 모드 |

### 실전 호출 예시

```bash
# 1. OneDrive 커넥터 최신 공식 스키마 실시간 탐색 및 명세 생성 (안전 모드)
python diagnose.py --connector "OneDrive"

# 2. 비대화형 JSON 파라미터 주입 후 대상 프로젝트에 실제 DataStore 생성 및 GE App 바인딩
python diagnose.py --project my-gcp-project --connector "Jira" --params-json '{"instance_uri":"https://example.atlassian.net"}' --apply

# 3. 특정 카탈로그 칩 기반으로 로컬 매니페스트 스캐폴딩
python diagnose.py --scaffold --chip gw-groupware-doc

# 4. 대화형 선택기로 기간계 커넥터 매니페스트 합성
python diagnose.py --interactive
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `LOCATION` | Discovery Engine 리전 | 미지정 시 `global` 적용 |
| `GE_APP_ID` | Gemini Enterprise App 인스턴스 ID | 미지정 시 Discovery Engine 목록 실시간 탐지 |
| `CONNECTOR_SERVICE_ACCOUNT` | 커넥터 실행 대행 서비스 계정 이메일 | 미지정 시 `ge-connector-sa@<PROJECT_ID>.iam.gserviceaccount.com` 자동 조합 |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: Zero-Catalog 실시간 커넥터 튜토리얼 검색 (`--connector`)
- 정적 `catalog.yaml` 없이 사용자가 지정한 커넥터명(`--connector "OneDrive"`, `"Notion"`, `"Jira"` 등)으로 Gemini Flash (`gemini-4-hydrogen`, `global`)와 Google Search Grounding을 호출해 최신 Google Cloud Discovery Engine 커넥터 가이드를 조회한다.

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

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 리포트 (`report.md`)**: 실행 시 현재 디렉터리에 자동 생성 및 덮어쓰기되며, 커넥터 스키마 요약, 인증 방식, 문서 레벨 ACL 설정, Data Store 프로비저닝 매니페스트 및 바인딩 명령을 포함한다.
- **검증 절차**:
  - `python diagnose.py --help`: 전체 15개 CLI 플래그와 도움말 출력 정상 확인
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 종료 코드 0 반환 및 가명(`sample-project-id`) 기반 `report.md` 생성 확인

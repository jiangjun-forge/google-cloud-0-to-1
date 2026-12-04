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

# 기술 상세 설계서 (TDD): Gemini Enterprise 하이코드 커스텀 에이전트 팩토리 (gemini-enterprise-factory-custom)

본 문서는 사내 엔지니어링 환경에서 구동하는 하이코드(High-code) 커스텀 에이전트 팩토리 및 Gemini Enterprise app 사내 갤러리 연동 도구(`gemini-enterprise-factory-custom`)의 CLI 옵션, 환경 변수, 기능 구현 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 토폴로지와 시퀀스 및 비기능 거버넌스 규약은 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (BR-*) | SDD (NFR-*) | TDD (FR-*) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (하이코드 에이전트 자동 구축 및 코드 생성) | **NFR-01** (순수 Python 단일 실행) | **FR-01** (에이전트 코어 코드 생성기) | `diagnose.py` |
| **BR-02** (엔터프라이즈 데이터 및 도구 템플릿) | **NFR-02** (표준 소프트웨어 스택 준수) | **FR-02** (BigQuery 및 시스템 도구 조립) | `diagnose.py` |
| **BR-03** (Agent Engine 런타임 배포 자동화) | **NFR-01**, **NFR-02** | **FR-03** (`deploy.py` 및 의존성 도출) | `diagnose.py` |
| **BR-04** (GitHub 저장소 직결 무인 배포) | **NFR-01**, **NFR-02** | **FR-04** (저장소 연동 파이프라인 컴파일러) | `diagnose.py` |
| **BR-05** (Gemini Enterprise app 사내 갤러리 연동) | **NFR-03** (결정론적 가상 실행) | **FR-04** (ADK 에이전트 바인딩 매니페스트) | `diagnose.py` |
| **BR-06** (엔터프라이즈 보안 및 격리 준수) | **NFR-03** (비식별화 및 보안 준수) | **FR-05** (IAM 권한 진단 및 마크다운 리포트) | `diagnose.py`, `report.md` |
| **BR-07** (표준 리소스 라벨링) | **NFR-04** (4대 표준 리소스 라벨링) | **FR-03**, **FR-05** (라벨링 자동 주입) | `diagnose.py` |
| **BR-08** (2단계 무인 온보딩 여정) | **NFR-05** (단독 배포 및 장애 격리) | **FR-06** (Agent Engine ChatOps 런타임) | `diagnose.py` |
| **BR-09** (Zero-Catalog 저장소, OpenAPI, 요구 사항 직결 합성) | **NFR-05** (단독 배포 및 장애 격리) | **FR-07** (추천 칩 및 직결 합성 배포) | `diagnose.py` |
| **BR-10** (배치 식별자 및 초안 격리) | **NFR-01** (표준 거버넌스 연계) | **FR-08** (선언적 레시피 및 케밥 케이스 표준) | `diagnose.py` |
| **BR-11** (폐쇄망 환경 회복 탄력성 보장) | **NFR-06** (2.0초 타임아웃 및 폴백) | **FR-09** (4계층 캐스케이드 로더 및 타임아웃 방어) | `diagnose.py` |
| **BR-12** (사전 중복 검증 인터셉터) | **NFR-01**, **NFR-05** | **FR-10** (사전 슬러그 및 명칭 중복 검증 인터셉터) | `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 배포 없이 가상 실행 검증 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project` | `str` | 자동 감지 | Google Cloud 프로젝트 ID (미지정 시 자동 감지) |
| `--catalog` | `str` | `None` | 선언적 커스텀 에이전트 카탈로그 파일 경로 (`catalog.yaml`) 또는 원격 URL |
| `--chip` | `int` (`1`, `2`, `3`, `4`) | `None` | 커스텀 아키텍처 칩 번호 직접 지정 (1: 스킬, 2: 노코드, 3: 커넥터, 4: 어드민) |
| `--custom-sa` | `str` | 자동 감지 | 커스텀 에이전트 서비스 계정 이메일 |
| `--deploy-curated` | `bool` (플래그) | `False` | 검증된 4대 핵심 상주형 커스텀 에이전트 일괄 생성, 배포 및 GE App 갤러리 등록 |
| `--ge-app-id` | `str` | 자동 감지 | Gemini Enterprise App 인스턴스 ID |
| `--interactive` | `bool` (플래그) | `False` | 로컬 아키텍처 대화형 선택기 가동 |
| `--prompt` | `str` | `None` | 사용자 정의 커스텀 에이전트 구축 프롬프트 또는 요구 사항 |
| `--region` | `str` | `us-central1` | Agent Engine 배포 리전 |
| `--repo` | `str` | `None` | GitHub 저장소 URL 기반 저장소 연동 자동 배포 |
| `--scaffold` | `bool` (플래그) | `False` | 로컬 단일 커스텀 에이전트 소스 코드 샘플 추출 보조 모드 |
| `--write-files` | `bool` (플래그) | `False` | `scaffold/` 폴더에 소스 파일 추출 |

### 실전 호출 예시

```bash
# 1. 사내 GitHub 저장소 URL 기반으로 Agent Engine 배포 및 GE App 사내 갤러리 등록
python diagnose.py --project my-gcp-project --repo https://github.com/example-corp/my-agent.git

# 2. 로컬 scaffold/ 디렉터리에 하이코드 에이전트 소스(agent.py, tools.py, deploy.py) 추출
python diagnose.py --scaffold --chip 2 --write-files

# 3. 검증된 4대 핵심 상주형 커스텀 에이전트 일괄 배포 및 갤러리 갱신
python diagnose.py --deploy-curated --region us-central1

# 4. 자유 프롬프트 기반으로 맞춤형 에이전트 스펙 합성
python diagnose.py --scaffold --prompt "BigQuery 매출 테이블 이상 징후 탐지 및 알림 에이전트"
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `REGION` | Agent Engine 배포 리전 | 미지정 시 `us-central1` 적용 |
| `GE_APP_ID` | Gemini Enterprise App 인스턴스 ID | 미지정 시 Discovery Engine 목록 실시간 탐지 |
| `CUSTOM_AGENT_SERVICE_ACCOUNT` | 커스텀 에이전트 배포 대행 서비스 계정 이메일 | 미지정 시 `custom-agent-sa@<PROJECT_ID>.iam.gserviceaccount.com` 자동 조합 |
| `BQ_DATASET_ID` | 하이코드 에이전트가 참조할 기본 BigQuery 데이터셋 ID | 선택적 오버라이드 (미지정 시 대화형 또는 기본 템플릿 사용) |
| `GITHUB_REPO_URL` | 직결 배포 대상 사내 GitHub 저장소 URL | `--repo` 미지정 시 참조 |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 하이코드 에이전트 코어 코드(`agent.py`) 자동 생성
- Google ADK 및 `google-genai` 통일 SDK를 기반으로 다단계 추론(Multi-step Reasoning)과 도구 호출(Function Calling)이 내장된 완성형 Python 코드를 생성한다.
- 입력된 도메인(금융 이상 거래 탐지, 스마트팩토리 설비 진단, SRE 장애 역추적 등)에 맞추어 시스템 지침, 도구 바인딩 및 `AdkApp` 래퍼 로직을 포함한다.

### FR-02: 엔터프라이즈 데이터 및 도구 명세(`tools.py`) 생성
- BigQuery 데이터셋 SQL 질의 도구, 사내 REST API 호출 도구, 또는 Google Workspace 연동 도구의 Python 함수와 타입 힌트를 생성한다.
- 도구 함수 내부의 인증 처리는 하드코딩을 배제하고 애플리케이션 기본 자격 증명(ADC) 및 환경 변수를 참조하도록 구성한다.

### FR-03: Agent Engine 런타임 배포 스펙(`deploy.py`, `requirements.txt`) 도출
- 생성된 Python 코드를 즉시 패키징하여 Agent Engine에 프로비저닝하고 GE App에 자동 등록하는 `deploy.py` 및 `requirements.txt`를 도출한다.

### FR-04: Gemini Enterprise app ADK 에이전트 바인딩 매니페스트 생성 및 연동 진단
- 배포된 Agent Engine 리소스를 Gemini Enterprise app에 `adkAgentDefinition`으로 등록하기 위한 JSON 페이로드를 생성한다.
- Gemini Enterprise app과 백엔드 프로젝트 간의 서비스 계정 호출 권한 및 도메인 제한 공유(Domain Restricted Sharing) 조직 정책 준수 여부를 사전 진단한다.

### FR-05: IAM 권한 진단 및 표준 마크다운 리포트 자동 생성
- 개발자 계정 및 실행 서비스 계정의 필수 IAM 권한(`roles/aiplatform.user`, `roles/discoveryengine.editor`)을 사전 점검한다.
- 진단 및 에이전트 생성 완료 시 생성된 파일 목록, 소스 코드 미리보기, 배포 가이드, Gemini Enterprise app 연동 매니페스트를 포함하는 `report.md`를 자동으로 생성 및 덮어쓴다.

### FR-06: Agent Engine 프로비저닝 및 ChatOps 4대 실행 도구 체계
- `python diagnose.py` 실행으로 Agent Engine에 ADK 기반 `GE Custom Agent Factory`를 프로비저닝하고 GE App에 `adkAgentDefinition`으로 바인딩한다.
- 런타임 내에 4대 Python 실행 도구를 장착하여 GE App 웹 대화창 명령을 Discovery Engine REST API로 직접 중계한다:
  1. `show_custom_catalog_tool`: 0~4번 전체 카탈로그 마크다운 표 실시간 브리핑
  2. `deploy_enterprise_agent_tool`: 사전 중복 검증 및 원클릭 프로비저닝 집행
  3. `check_deployment_status_tool`: 백그라운드 LRO 빌드/배포 상태 비동기 추적 및 갤러리 등록 완결
  4. `list_deployed_agents_tool`: 사내 갤러리 활성 에이전트 목록 및 리소스 유형 정밀 조회

### FR-07: 추천 질문 칩 및 MAX_SUGGESTIONS_COUNT 제약 대응 인터랙션
- GE App 시스템 제약(추천 질문 칩 최대 3개 표시 한도)에 대응하여 핵심 칩 3개를 우선 노출하고, 전체 카탈로그는 `show_custom_catalog_tool` 및 번호 기반 자연어 호출로 배포할 수 있도록 인터랙션을 표준화한다.

### FR-08: 선언적 커스텀 레시피 아키텍처 및 케밥 케이스 표준
- Python 코드 수정 없이 신규 에이전트를 추가할 수 있도록 선언적 카탈로그 파일(`catalog.yaml`) 분리 구조를 지원하며, 모든 식별자는 소문자 케밥 케이스(kebab-case) 표준을 준수한다.

### FR-09: 4계층 캐스케이드 로더 및 폐쇄망 환경 소켓 타임아웃 방어
- 카탈로그 탐색 시 CLI 인자, 환경 변수, 로컬 파일, 내장 시드 4단계 캐스케이드 폴백을 제공하며, 원격 요청 시 2.0초 소켓 타임아웃을 강제한다.

### FR-10: 사전 슬러그 및 명칭 중복 검증 인터셉터
- 신규 에이전트 배포 요청 시 기존 GE App 등록 상태를 사전 스캔하여 기등록 활성 에이전트 발견 시 불필요한 빌드를 즉시 중단하고 기등록 안내를 반환한다.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 리포트 (`report.md`)**: 실행 시 현재 디렉터리에 자동 생성 및 덮어쓰기되며, Agent Engine 프로비저닝 명세, 장착 도구 목록, IAM 점검 결과 및 GE App 사내 갤러리 등록 상태를 포함한다.
- **검증 절차**:
  - `python diagnose.py --help`: 전체 14개 CLI 플래그와 도움말 출력 정상 확인
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 종료 코드 0 반환 및 가명(`sample-project-id`) 기반 `report.md` 생성 확인

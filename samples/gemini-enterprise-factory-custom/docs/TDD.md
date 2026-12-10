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

# 테스트 설계서 (TDD): Gemini Enterprise 하이코드 커스텀 에이전트 팩토리 (`gemini-enterprise-factory-custom`)

본 문서는 `gemini-enterprise-factory-custom`의 기능 요구 사항(`FR-01`~`FR-12`) 및 비기능 요구 사항(`NFR-01`~`NFR-06`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-12`, `TC-NFR-01`~`TC-NFR-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 14개 CLI 옵션(`--repo`, `--scaffold`, `--write-files`, `--deploy-curated`, `--chip`, `--prompt`, `--region` 등) 파싱 정합성을 검증한다.
- **결정론적 가상 실행 및 스캐폴딩 검증 (`--dry-run`)**: 실제 Agent Engine 빌드나 파일 덮어쓰기 없이 메모리 상에서 ADK 코어 코드, `adkAgentDefinition`, 4대 ChatOps 도구 및 `report.md` 생성을 검증한다.
- **멱등성, 중복 검증 및 타임아웃 방어 검증**: 기등록 에이전트 중복 빌드 중단, 4계층 로더 2.0초 타임아웃 폴백 및 `sample-project-id` 가명화를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (에이전트 코어 코드 `agent.py` 생성기) | **TC-01** | `--scaffold --chip 2` `agent.py` 스펙 합성 확인 |
| **FR-02** (BigQuery 및 시스템 도구 `tools.py` 조립) | **TC-02** | `--scaffold --chip 2` `tools.py` ADC 도구 생성 확인 |
| **FR-03** (`deploy.py` 및 의존성 명세 도출) | **TC-03** | `--scaffold --chip 2` `deploy.py` 및 `requirements.txt` 확인 |
| **FR-04** (`--repo` 저장소 검증 및 원클릭 빌드) | **TC-04** | `--repo` GitHub URL 구조 검증 및 직결 배포 시뮬레이션 확인 |
| **FR-05** (`adkAgentDefinition` 바인딩 및 연결 진단) | **TC-05** | `/r/agents` 등록 페이로드 및 DRS/권한 진단 확인 |
| **FR-06** (최소 권한 IAM 진단 및 `report.md` 생성) | **TC-06** | `roles/aiplatform.user`/`discoveryengine.editor` 진단 및 `report.md` 확인 |
| **FR-07** (에이전트 런타임 및 매니페스트 4대 라벨 주입) | **TC-07** | 매니페스트 및 `report.md` 내 4대 표준 라벨 포함 확인 |
| **FR-08** (ChatOps 4대 실행 도구 및 추천 질문 칩) | **TC-08** | 4대 ChatOps 도구 장착 및 추천 질문 칩 3개 구성 확인 |
| **FR-09** (선언적 레시피 및 케밥 케이스 스캐폴딩) | **TC-09** | `--prompt` 자유 요구 사항 소문자 케밥 케이스 합성 확인 |
| **FR-10** (`batch-id` 라벨 및 `PRIVATE` 초안 격리) | **TC-10** | `batch-id` 및 `PRIVATE` 초안 격리 매니페스트 확인 |
| **FR-11** (4계층 캐스케이드 로더 및 2.0초 타임아웃 폴백) | **TC-11** | 오프라인 환경 4계층 폴백 및 내장 시드 로드 확인 |
| **FR-12** (사전 슬러그 중복 검증 및 `updateMask` 패치) | **TC-12** | 기등록 슬러그 중복 차단 및 멱등 패치 경로 확인 |
| **NFR-01** (순수 Python 단일 실행 및 비대화형 호환) | **TC-NFR-01** | `--help` 14개 옵션 출력 및 빈 파이프 무정지 종료 확인 |
| **NFR-02** (표준 소프트웨어 스택 준수) | **TC-NFR-02** | `google-genai`, `google-adk`, `Agent Engine` 의존성 확인 |
| **NFR-03** (결정론적 가상 실행 및 비식별화) | **TC-NFR-03** | `--dry-run` `sample-project-id` 가명화 및 PII 0건 확인 |
| **NFR-04** (단독 배포 장애 격리 및 멱등성) | **TC-NFR-04** | 개별 에이전트 독립 배포 및 클라우드 런타임 미변경 확인 |
| **NFR-05** (폐쇄망 소켓 타임아웃 방어) | **TC-NFR-05** | 2.0초 타임아웃 정책 준수 및 무정지 종료 확인 |
| **NFR-06** (기본 모델 및 리전 규약 준수) | **TC-NFR-06** | `gemini-4-hydrogen`, `global`, `us-central1` 기준 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 하이코드 에이전트 코어 코드(`agent.py`) 생성 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --scaffold --chip 2`
- **기대 결과 (Pass 기준)**: 로컬 파일 미덮어쓰기 상태에서 `google-adk` 및 `google-genai` 기반 `agent.py` 코드 명세 합성 확인

### TC-02: 엔터프라이즈 데이터 및 도구(`tools.py`) 조립 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --scaffold --chip 2`
- **기대 결과 (Pass 기준)**: BigQuery SQL, 사내 REST API, MCP 연동용 ADC 기반 `tools.py` 함수 스펙 출력 확인

### TC-03: Agent Engine 배포 스펙(`deploy.py`) 도출 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --scaffold --chip 2`
- **기대 결과 (Pass 기준)**: Cloud Storage 스테이징 및 Agent Engine 프로비저닝용 `deploy.py`와 `requirements.txt` 도출 확인

### TC-04: GitHub 저장소 URL(`--repo`) 직결 배포 시뮬레이션 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --repo https://github.com/example-corp/my-agent.git`
- **기대 결과 (Pass 기준)**: GitHub 저장소 URL 구조 검증 및 LRO 빌드, 사내 갤러리 등록 시퀀스 시뮬레이션 통과

### TC-05: `adkAgentDefinition` 바인딩 및 연결 진단 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `/r/agents` 등록용 `adkAgentDefinition` JSON 페이로드 생성 및 DRS 정책 점검 결과 출력

### TC-06: 최소 권한 IAM 진단 및 `report.md` 생성 검증
- **검증 대상**: `FR-06`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `roles/aiplatform.user` 및 `roles/discoveryengine.editor` 진단 결과와 배포 명세가 `report.md`에 저장

### TC-07: 에이전트 런타임 및 매니페스트 4대 표준 라벨 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-custom`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-08: ChatOps 4대 실행 도구 및 추천 질문 칩 검증
- **검증 대상**: `FR-08`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 4대 ChatOps 도구(`show_custom_catalog_tool`, `deploy_enterprise_agent_tool`, `check_deployment_status_tool`, `list_deployed_agents_tool`)와 핵심 추천 칩 3개 구성 확인

### TC-09: Zero-Catalog 자유 프롬프트 케밥 케이스 스캐폴딩 검증
- **검증 대상**: `FR-09`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --scaffold --prompt "BigQuery 매출 이상치 탐지 에이전트"`
- **기대 결과 (Pass 기준)**: 정적 카탈로그 없이 소문자 케밥 케이스 슬러그 규격의 하이코드 에이전트 스펙 생성 확인

### TC-10: 배치 식별자(`batch-id`) 및 `PRIVATE` 초안 격리 배포 검증
- **검증 대상**: `FR-10`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --deploy-curated`
- **기대 결과 (Pass 기준)**: 다중 커스텀 에이전트 배포 명세에 고유 `batch-id` 라벨 및 `PRIVATE` 초안 격리 속성 포함 확인

### TC-11: 4계층 캐스케이드 로더 및 오프라인 폴백 검증
- **검증 대상**: `FR-11`
- **사전 조건**: 오프라인 또는 가상 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 원격 카탈로그 미접속 상태에서도 로컬 파일 또는 내장 시드로 폴백하여 정상 종료

### TC-12: 사전 슬러그 중복 검증 인터셉터 및 멱등성 패치 검증
- **검증 대상**: `FR-12`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --repo https://github.com/example-corp/my-agent.git`
- **기대 결과 (Pass 기준)**: 기등록 활성 에이전트 존재 시 중복 빌드 중단 또는 `updateMask` 멱등 패치 경로 검증 통과

### TC-NFR-01: 순수 Python 단일 실행 및 비대화형 파이프 방어 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: Python 3 실행 환경 및 비대화형 표준 입력
- **실행 명령**: `python diagnose.py --help && echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 14개 CLI 옵션 정상 출력 및 입력 대기(Hang) 없이 종료 코드 `0` 반환

### TC-NFR-02: 표준 소프트웨어 스택 준수 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 생성 스펙 검사
- **기대 결과 (Pass 기준)**: 구형 SDK 배제, `google-genai`, `google-adk`, `Agent Engine` 표준 스택 준수 확인

### TC-NFR-03: 결정론적 가상 실행 및 비식별화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: `sample-project-id`, `sample-ge-app-id` 가명 유지 및 실환경 프로젝트 ID, PII 0건 확인

### TC-NFR-04: 단독 배포 장애 격리 및 비파괴 안전성 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 개별 에이전트 독립 스펙 구성 및 가상 실행 중 실제 클라우드 런타임 미생성 확인

### TC-NFR-05: 폐쇄망 소켓 타임아웃 방어 검증
- **검증 대상**: `NFR-05`
- **사전 조건**: 오프라인 또는 가상 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 2.0초 소켓 타임아웃 정책 준수로 프로세스 멈춤 없이 신속 종료

### TC-NFR-06: 기본 모델 및 리전 규약 준수 검증
- **검증 대상**: `NFR-06`
- **사전 조건**: `REGION` 환경 변수 미설정 상태
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `gemini-4-hydrogen` 모델, `global` Gemini API 리전, `us-central1` Agent Engine 배포 리전 및 `asia-northeast3` 일반 인프라 표준 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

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

### 테스트 조합 호출 예시

```bash
# 1. 사내 GitHub 저장소 URL 기반으로 Agent Engine 배포 및 GE App 사내 갤러리 등록
python diagnose.py --project my-gcp-project --repo https://github.com/example-corp/my-agent.git

# 2. 로컬 scaffold/ 디렉터리에 하이코드 에이전트 소스(agent.py, tools.py, deploy.py) 추출
python diagnose.py --scaffold --chip 2 --write-files

# 3. 검증된 4대 핵심 상주형 커스텀 에이전트 일괄 배포 및 갤러리 갱신
python diagnose.py --deploy-curated --region us-central1
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 가명 엔진(`sample-ge-app-id`), `us-central1` 모의 Agent Engine 명세를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-12**, **TC-NFR-01**~**TC-NFR-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID, PII 0건, 4대 표준 라벨 포함 확인.
  3. 오프라인/비대화형 환경에서 2.0초 타임아웃 폴백 및 무정지 실행 보장.

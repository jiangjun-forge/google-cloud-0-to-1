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

본 문서는 `gemini-enterprise-factory-custom`의 기능 요구 사항(`FR-01`~`FR-10`) 및 비기능 요구 사항(`NFR-01`~`NFR-06`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 14개 CLI 옵션(`--repo`, `--scaffold`, `--write-files`, `--deploy-curated`, `--chip`, `--prompt`, `--region` 등) 파싱 정합성을 검증한다.
- **결정론적 가상 실행 및 스캐폴딩 검증 (`--dry-run`)**: 실제 Agent Engine 빌드나 파일 덮어쓰기 없이 메모리 상에서 ADK 코어 코드, `adkAgentDefinition`, 4대 ChatOps 도구 및 `report.md` 생성을 검증한다.
- **멱등성, 중복 검증 및 타임아웃 방어 검증**: 기등록 에이전트 중복 빌드 중단, 4계층 로더 2.0초 타임아웃 폴백 및 `sample-project-id` 가명화를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01**~**FR-03** (하이코드 `agent.py`/`tools.py`/`deploy.py` 생성) | **TC-02**, **TC-03** | `--dry-run` 및 `--scaffold --chip 2` 스펙 합성 확인 |
| **FR-04**, **FR-05** (ADK 바인딩, IAM 진단, `report.md`) | **TC-02**, **TC-05** | `adkAgentDefinition` 및 4대 표준 라벨 포함 확인 |
| **FR-06**, **FR-07** (ChatOps 4대 도구 및 추천 칩) | **TC-02**, **TC-04** | 장착 도구 4종 및 `--repo` 직결 시뮬레이션 확인 |
| **FR-08**~**FR-10** (레시피, 4계층 로더, 중복 검증 인터셉터) | **TC-04**, **TC-06** | 케밥 케이스, 2.0초 타임아웃 폴백 및 중복 차단 확인 |
| **NFR-01**~**NFR-06** (단일 실행, 스택, 가명화, 라벨, 격리, 폴백) | **TC-01**, **TC-02**, **TC-05**, **TC-06** | 14개 옵션 출력, 비대화형 무정지, PII 0건 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 14개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 4대 도구 명세 생성 검증
- **검증 대상**: `FR-04`~`FR-06`, `NFR-02`, `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, `sample-project-id`, `us-central1` 기반 4대 도구 명세 및 `report.md` 생성

### TC-03: 가상 실행 모드 스캐폴딩 스펙 합성 검증
- **검증 대상**: `FR-01`~`FR-03`, `FR-07`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --scaffold --chip 2`
- **기대 결과 (Pass 기준)**: 로컬 파일 미덮어쓰기 상태에서 `agent.py`/`tools.py`/`deploy.py` 스펙 합성 검증

### TC-04: GitHub 저장소 URL 기반 직결 배포 및 슬러그 검증
- **검증 대상**: `FR-04`, `FR-08`, `FR-10`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --repo https://github.com/example-corp/my-agent.git`
- **기대 결과 (Pass 기준)**: GitHub 저장소 URL 기반 직결 배포 및 케밥 케이스 슬러그 검증 통과

### TC-05: 4대 표준 라벨링 및 비식별화 감사 검증
- **검증 대상**: `FR-05`, `NFR-03`, `NFR-04`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 4대 표준 라벨 포함, 실환경 프로젝트 ID, PII 0건 확인

### TC-06: 비대화형 파이프 입력 방어 및 읽기 전용 안전성 검증
- **검증 대상**: `FR-09`, `NFR-05`, `NFR-06`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환 및 클라우드 런타임 미생성 확인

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
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID, PII 0건, 4대 표준 라벨 포함 확인.
  3. 오프라인/비대화형 환경에서 2.0초 타임아웃 폴백 및 무정지 실행 보장.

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

# 테스트 설계서 (TDD): Gemini Enterprise 실시간 데이터 커넥터 리졸버 (`gemini-enterprise-factory-connector`)

본 문서는 `gemini-enterprise-factory-connector`의 기능 요구 사항(`FR-01`~`FR-08`) 및 비기능 요구 사항(`NFR-01`~`NFR-05`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-08`, `TC-NFR-01`~`TC-NFR-05`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 15개 CLI 옵션(`--connector`, `--params-json`, `--apply`, `--ge-app-id`, `--scaffold`, `--chip` 등) 파싱 정합성을 검증한다.
- **안전 모드 및 가상 실행 검증 (`--dry-run`)**: `--apply` 미지정 시 실제 GCP API 변경 없이 커넥터 스키마 파싱, 문서 레벨 ACL 설정, 고유 `DataStore ID` 합성 및 `report.md` 생성을 검증한다.
- **시크릿 마스킹 및 타임아웃 방어 검증**: OAuth/API 토큰 평문 미노출(`<REDACTED_SECRET>`), 4대 표준 라벨 및 비대화형/오프라인 폴백을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (`--connector` 기반 Google Search Grounding 검색) | **TC-01** | `--connector "OneDrive"` 공식 스키마 탐색 시뮬레이션 확인 |
| **FR-02** (인증 스키마 파싱 및 대화형 입력 검증기) | **TC-02** | `--params-json` 인증 파라미터 파싱 및 누락 검증 확인 |
| **FR-03** (Discovery Engine `DataStore`/`DataConnector` 생성 및 바인딩) | **TC-03** | `--apply` 안전 경계 및 프로비저닝 시퀀스 시뮬레이션 확인 |
| **FR-04** (Document-level ACL 및 Identity Mapping 주입) | **TC-04** | `DataConnector` 페이로드 내 3단계 ACL 및 매핑 포함 확인 |
| **FR-05** (정기 및 증분 동기화 스케줄 구성) | **TC-05** | 매니페스트 내 1시간 정기 증분 동기화 스케줄 확인 |
| **FR-06** (IAM 진단, 4대 표준 라벨 및 `report.md` 생성) | **TC-06** | `report.md` 생성, API 진단 및 4대 표준 라벨 포함 확인 |
| **FR-07** (고유 접미사 기반 다중 DataStore ID 생성) | **TC-07** | 고유 타임스탬프 접미사 `DataStore ID` 충돌 방어 확인 |
| **FR-08** (2.0초 타임아웃 및 결정론적 폴백) | **TC-08** | 오프라인 폴백 가이드 반환 및 중단 없는 종료 확인 |
| **NFR-01** (순수 Python 단일 실행 및 비대화형 호환) | **TC-NFR-01** | `--help` 15개 옵션 출력 및 빈 파이프 무정지 종료 확인 |
| **NFR-02** (시크릿 및 PII 비노출) | **TC-NFR-02** | `<REDACTED_SECRET>` 마스킹 및 평문 시크릿, PII 0건 확인 |
| **NFR-03** (결정론적 가상 실행 보장) | **TC-NFR-03** | `--dry-run` `sample-project-id` 가명화 및 미변경 확인 |
| **NFR-04** (에어갭 소켓 타임아웃 방어) | **TC-NFR-04** | 2.0초~10.0초 타임아웃 내 프로세스 무정지 확인 |
| **NFR-05** (기본 모델 및 리전 규약 준수) | **TC-NFR-05** | `gemini-4-hydrogen`, `global`, `asia-northeast3` 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: Zero-Catalog 실시간 커넥터 튜토리얼 검색 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --connector "OneDrive"`
- **기대 결과 (Pass 기준)**: 정적 카탈로그 없이 지정 커넥터(`OneDrive`)의 인증 유형 및 필수 파라미터 스키마 출력

### TC-02: 비대화형 JSON 인증 파라미터 파싱 및 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --connector "Jira" --params-json '{"instance_uri":"https://example.atlassian.net"}'`
- **기대 결과 (Pass 기준)**: 비대화형 JSON 파라미터가 정상 파싱되어 커넥터 페이로드에 반영

### TC-03: 대상 GCP 프로젝트 실연동(`--apply`) 시퀀스 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --connector "OneDrive" --apply`
- **기대 결과 (Pass 기준)**: 가상 실행 모드에서 실제 API 쓰기 없이 `DataStore` 생성, `DataConnector` 구성, 엔진 바인딩 3단계 시퀀스 검증

### TC-04: 문서 레벨 ACL 및 Cloud Identity 매핑 페이로드 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `PUBLIC`, `GROUP_RESTRICTED`, `USER_RESTRICTED` 3단계 접근 격리 및 Cloud Identity 매핑 설정 포함 확인

### TC-05: 정기 및 증분 색인 동기화 스케줄 구성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: **TC-04** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 커넥터 매니페스트 내 1시간 정기 증분 동기화 및 전체 재색인 주기 포함 확인

### TC-06: IAM 권한 진단, 4대 표준 라벨 및 `report.md` 생성 검증
- **검증 대상**: `FR-06`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `report.md` 생성 및 `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-connector`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-07: 다중 인스턴스 고유 접미사 DataStore ID 충돌 방어 검증
- **검증 대상**: `FR-07`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --connector "Jira"`
- **기대 결과 (Pass 기준)**: 생성된 `DataStore ID`에 고유 타임스탬프 접미사가 부여되어 기존 인스턴스 덮어쓰기 방지 확인

### TC-08: 폐쇄망 및 외부 검색 장애 결정론적 폴백 검증
- **검증 대상**: `FR-08`
- **사전 조건**: 오프라인 또는 가상 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 검색 불가 시에도 내장 폴백 가이드와 매니페스트를 중단 없이 출력하고 종료 코드 `0` 반환

### TC-NFR-01: 순수 Python 단일 실행 및 비대화형 파이프 방어 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: Python 3 실행 환경 및 비대화형 표준 입력
- **실행 명령**: `python diagnose.py --help && echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 15개 CLI 옵션 정상 출력 및 입력 대기(Hang) 없이 종료 코드 `0` 반환

### TC-NFR-02: 시크릿 마스킹 및 PII 비노출 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: `<REDACTED_SECRET>` 마스킹 준수, 평문 OAuth/API 토큰 및 실환경 PII 0건 확인

### TC-NFR-03: 결정론적 가상 실행 및 가명화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `sample-project-id`, `sample-ge-app-id` 가명 유지 및 실제 클라우드 자원 미생성 확인

### TC-NFR-04: 에어갭 소켓 타임아웃 방어 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: 오프라인 또는 가상 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 2.0초~10.0초 타임아웃 정책 준수로 프로세스 멈춤 없이 신속 종료

### TC-NFR-05: 기본 모델 및 리전 규약 준수 검증
- **검증 대상**: `NFR-05`
- **사전 조건**: `LOCATION` 환경 변수 미설정 상태
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `gemini-4-hydrogen` 모델, `global` Discovery Engine 리전, `asia-northeast3` 일반 인프라 리전 표준 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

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

### 테스트 조합 호출 예시

```bash
# 1. OneDrive 커넥터 최신 공식 스키마 실시간 탐색 및 명세 생성 (안전 모드)
python diagnose.py --connector "OneDrive"

# 2. 비대화형 JSON 파라미터 주입 후 대상 프로젝트에 실제 DataStore 생성 및 GE App 바인딩
python diagnose.py --project my-gcp-project --connector "Jira" --params-json '{"instance_uri":"https://example.atlassian.net"}' --apply

# 3. 특정 카탈로그 칩 기반으로 로컬 매니페스트 스캐폴딩
python diagnose.py --scaffold --chip gw-groupware-doc
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 가명 엔진(`sample-ge-app-id`), 모의 Confluence/Jira 커넥터 스키마를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-08**, **TC-NFR-01**~**TC-NFR-05** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 평문 시크릿, 실환경 프로젝트 ID, PII 0건, 4대 표준 라벨 포함 확인.
  3. `--apply` 미지정 시 비파괴 안전 모드 및 오프라인 폴백 보장.

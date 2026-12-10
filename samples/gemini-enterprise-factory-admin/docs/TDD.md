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

# 테스트 설계서 (TDD): Gemini Enterprise 어드민 및 배치 거버넌스 모듈 (`gemini-enterprise-factory-admin`)

본 문서는 `gemini-enterprise-factory-admin`의 기능 요구 사항(`FR-01`~`FR-08`) 및 비기능 요구 사항(`NFR-01`~`NFR-05`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-08`, `TC-NFR-01`~`TC-NFR-05`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 17개 CLI 옵션(`--batch-id`, `--demote-batch`, `--promote-batch`, `--cleanup-batch`, `--connector-health`, `--ge-app-id` 등) 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 실제 Agent Engine 배포나 삭제 없이 배치 제어, 커넥터 헬스체크, BigQuery 30/60일 미사용 ROI SQL 및 `report.md` 생성을 검증한다.
- **보안 및 타임아웃 회복 탄력성 검증**: EUC Pass-through 인가 경계 안내, `aid` 정규식/SQL 검증 및 비대화형, 에어갭 타임아웃 방어를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (`--batch-id`, `--demote-batch`, `--promote-batch`, `--cleanup-batch`) | **TC-01** | `--batch-id` 및 선별 비공개/승격/회수 시뮬레이션 확인 |
| **FR-02** (Discovery Engine 에이전트/커넥터 동기화 진단) | **TC-02** | `--connector-health` 동기화 및 OAuth 토큰 상태 확인 |
| **FR-03** (BigQuery 미사용 좀비 ROI 감사 SQL 생성기) | **TC-03** | 30/60일 미사용 좀비 ROI 감사 SQL 포함 확인 |
| **FR-04** (BigQuery 텔레메트리 및 429 에러 추적 SQL) | **TC-04** | 토큰 소비 톱 10 및 429 역추적 SQL 포함 확인 |
| **FR-05** (배치 상태, 공유 범위 변경 및 삭제 도구) | **TC-05** | `--cleanup-batch` 일괄 제어 및 비파괴 시뮬레이션 확인 |
| **FR-06** (Cloud Logging 싱크 빌더 및 콘솔 딥링크) | **TC-06** | 로그 싱크 구성 스크립트 및 GE Admin Bare URL 확인 |
| **FR-07** (어드민 인프라 및 BigQuery 4대 표준 라벨 주입) | **TC-07** | 리소스 생성 가이드 내 4대 표준 라벨 플래그 확인 |
| **FR-08** (2.0초 타임아웃 및 결정론적 폴백 `report.md`) | **TC-08** | 오프라인 폴백 및 `report.md` 자동 생성 확인 |
| **NFR-01** (순수 Python 단일 실행 및 비대화형 호환) | **TC-NFR-01** | `--help` 17개 옵션 출력 및 빈 파이프 무정지 종료 확인 |
| **NFR-02** (EUC OAuth 최소 권한 경계 및 PII 비노출) | **TC-NFR-02** | EUC 인가 경계 안내 및 자격 증명 평문, PII 0건 확인 |
| **NFR-03** (결정론적 가상 실행 보장) | **TC-NFR-03** | `--dry-run` `sample-project-id` 가명화 및 미변경 확인 |
| **NFR-04** (외부 호출 소켓 타임아웃 방어) | **TC-NFR-04** | 2.0초~10.0초 타임아웃 내 프로세스 무정지 확인 |
| **NFR-05** (기본 모델 및 리전 규약 준수) | **TC-NFR-05** | `gemini-4-hydrogen`, `global`, `asia-northeast3` 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 벌크 배치(`batch-id`) 조회 및 선별 비공개, 승격 시뮬레이션 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --batch-id bulk-20261203-093000 --demote-batch bulk-20261203-093000`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 지정 `batch-id` 소속 자산 필터링 및 `PRIVATE` 전환 시뮬레이션 정상 수행

### TC-02: 에이전트, 스킬 및 커넥터 동기화 헬스체크 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --connector-health`
- **기대 결과 (Pass 기준)**: 등록 에이전트, 스킬 및 `DataStore`/`DataConnector` 동기화, OAuth 토큰 이상 여부 표 출력

### TC-03: 활성 사용자 및 30/60일 미사용 좀비 ROI 감사 SQL 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 부서별 DAU/MAU 및 30일/60일 호출 0건 좀비 자산 식별용 BigQuery SQL 포함 확인

### TC-04: 토큰 소비 톱 10 및 429 쓰로틀링 역추적 SQL 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 부서별, 계정별 토큰 소비 톱 10 및 429 `RESOURCE_EXHAUSTED` 역추적 BigQuery SQL 포함 확인

### TC-05: 에이전트 배치 상태, 공유 제어 및 일괄 회수 시뮬레이션 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --cleanup-batch bulk-20261203-093000`
- **기대 결과 (Pass 기준)**: 지정 `batch-id` 일괄 회수 시뮬레이션 정상 수행 및 실제 클라우드 자산 미삭제 확인

### TC-06: Cloud Logging 싱크 스크립트 및 콘솔 딥링크 검증
- **검증 대상**: `FR-06`
- **사전 조건**: **TC-03** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: BigQuery 로그 싱크 구성 명령어 및 Google Cloud Console GE Admin Bare URL 포함 확인

### TC-07: 어드민 인프라 및 BigQuery 4대 표준 라벨 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: **TC-03** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-factory-admin`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-08: 에어갭 폴백 및 마크다운 리포트(`report.md`) 자동 생성 검증
- **검증 대상**: `FR-08`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 연결 없이 결정론적 폴백으로 `report.md` 정상 생성 및 덮어쓰기 확인

### TC-NFR-01: 순수 Python 단일 실행 및 비대화형 파이프 방어 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: Python 3 실행 환경 및 비대화형 표준 입력
- **실행 명령**: `python diagnose.py --help && echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 17개 CLI 옵션 정상 출력 및 입력 대기(Hang) 없이 종료 코드 `0` 반환

### TC-NFR-02: EUC OAuth 최소 권한 경계 및 PII 비노출 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: **TC-08** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: EUC OAuth Pass-through 경계 명시, 자격 증명 평문 및 PII 0건 확인

### TC-NFR-03: 결정론적 가상 실행 및 가명화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `sample-project-id`, `sample-ge-app-id` 가명 유지 및 실제 클라우드 자산 미변경 확인

### TC-NFR-04: 외부 호출 소켓 타임아웃 방어 검증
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
| `--dry-run` | flag (`bool`) | `False` | 실제 배포 없이 가상 실행으로 프로비저닝 명세와 거버넌스 로직을 검증한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `--project` | `str` | 자동 감지 (`PROJECT_ID`) | Google Cloud 프로젝트 ID. |
| `--batch-id` | `str` | `""` | 감사할 벌크 생성 배치 ID(예: `bulk-20261203-093000`). |
| `--catalog` | `str` | `None` | 선언적 어드민 카탈로그 파일 경로(`catalog.yaml`) 또는 원격 URL. |
| `--chip` | `str` | `None` | 어드민 관리 칩 번호(1~9) 또는 슬러그 직접 지정. |
| `--cleanup-batch` | `str` | `""` | 지정된 `batch-id` 테스트 자산을 일괄 회수한다. |
| `--connector-health` | flag (`bool`) | `False` | 연동된 `DataStore`/커넥터 동기화 및 ACL 헬스체크를 실행한다. |
| `--demote-batch` | `str` | `""` | 지정된 `batch-id` 자산을 선별 비공개(`PRIVATE`)로 전환한다. |
| `--deploy-engine` | flag (`bool`) | `False` | Agent Engine 프로비저닝을 실행한다(기본 실행과 동일). |
| `--ge-app-id` | `str` | 자동 감지 (`GE_APP_ID`) | Gemini Enterprise app 인스턴스 ID. |
| `--interactive` | flag (`bool`) | `False` | 로컬 대화형 번호 선택기를 가동한다. |
| `--location` | `str` | `global` (`LOCATION`) | Vertex AI 및 Discovery Engine 리전. |
| `--promote-batch` | `str` | `""` | 지정된 `batch-id` 자산을 `ALL_USERS`로 일괄 승격한다. |
| `--prompt` | `str` | `None` | 사용자 정의 어드민 문의 내용. |
| `--sa` | `str` | 환경 변수 (`ADMIN_SERVICE_ACCOUNT`) | 어드민 실행 대행 서비스 계정 이메일. |
| `--scaffold` | flag (`bool`) | `False` | 로컬 단일 어드민 가이드 생성 보조 모드를 실행한다. |

### 테스트 조합 호출 예시

```bash
# 1. 특정 벌크 배치 자산 감사 및 선별 비공개 전환
python diagnose.py --project my-ge-proj --ge-app-id my-app --batch-id bulk-20261203-093000 --demote-batch bulk-20261203-093000

# 2. 연동 커넥터 동기화 및 ACL 헬스체크 실행
python diagnose.py --connector-health

# 3. 테스트 배치 일괄 회수
python diagnose.py --cleanup-batch bulk-20261203-093000
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 가명 엔진(`sample-ge-app-id`) 및 모의 배치/커넥터 텔레메트리를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-08**, **TC-NFR-01**~**TC-NFR-05** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID, 자격 증명 평문, PII 0건, 4대 표준 라벨 포함 확인.
  3. 오프라인/비대화형 환경에서 타임아웃 방어 및 무정지 실행 보장.

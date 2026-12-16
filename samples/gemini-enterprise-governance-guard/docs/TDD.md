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

# 테스트 설계서 (TDD): Gemini Enterprise 에이전트 마켓플레이스 차단 및 사내 거버넌스 진단기 (`gemini-enterprise-governance-guard`)

본 문서는 `gemini-enterprise-governance-guard`의 기능 요구 사항(`FR-01`~`FR-06`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-06`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--ge-app-id`, `--json`, `--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 API 호출 없이 마켓플레이스 통제, 미승인 외부 스킬, WIF SSO 속성 매핑 누락 3대 범주 진단과 복구 CLI 생성을 1초 이내에 검증한다.
- **JSON 출력 및 비대화형 호환성 검증**: `--json` 파이프라인 출력, 비대화형 실행 무정지 및 `sample-project-id` 가명화를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **FR-01** (계층형 설정 및 GE App, WIF Pool 파싱) | **TC-01** | `--help` 및 `--ge-app-id prod-ge-app` 반영 확인 |
| **FR-02** (3대 거버넌스 상태 정밀 감사) | **TC-02** | 마켓플레이스, 외부 스킬, WIF 클레임 `CRITICAL` 판정 확인 |
| **FR-03** (`--dry-run` 시뮬레이션 스모크 모드) | **TC-03** | 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 확인 |
| **FR-04** (`--json` 구조화 표준 출력) | **TC-04** | `--dry-run --json` 유효한 JSON 파싱 및 3대 항목 확인 |
| **FR-05** (`update-oidc` 처방, 콘솔 URL 및 `report.md`) | **TC-05** | `report.md` 생성, `update-oidc` 명령 및 콘솔 URL 확인 |
| **FR-06** (WIF 풀 및 거버넌스 4대 표준 라벨 주입) | **TC-06** | 처방 명령어 내 4대 표준 라벨 플래그 포함 확인 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **NFR-01** (최소 IAM 권한 준수) | **TC-NFR-01** | 읽기 전용 실행 및 클라우드 정책, 스킬 미변경 확인 |
| **NFR-02** (비대화형 환경 호환성) | **TC-NFR-02** | 빈 표준 입력 파이프에서 입력 대기 없이 종료 확인 |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-NFR-03** | 가명(`sample-project-id`) 유지 및 IdP 테넌트, PII 0건 확인 |
| **NFR-04** (기본 제어 평면 리전 규약 준수) | **TC-NFR-04** | Workforce Pools 및 GE 엔진 `global` 제어 평면 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 환경 설정 및 커스텀 GE App ID 지정 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help && python diagnose.py --dry-run --ge-app-id prod-ge-app`
- **기대 결과 (Pass 기준)**: 5개 CLI 옵션 정상 출력 및 지정 `GE_APP_ID`(`prod-ge-app`)가 진단 결과에 반영

### TC-02: 3대 거버넌스 상태 정밀 감사 판정 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 마켓플레이스 차단, 미승인 외부 웹훅 스킬, Entra ID WIF 클레임 누락 3대 항목 판정 표 출력

### TC-03: 가상 실행(`--dry-run`) 시뮬레이션 속도 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 내 종료 코드 `0` 반환

### TC-04: 자동화 파이프라인용 JSON 구조화 출력 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 3대 거버넌스 항목 및 상태 필드 포함

### TC-05: 복구 처방 명령어, 콘솔 가이드 및 `report.md` 생성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `report.md` 생성 및 `gcloud iam workforce-pools providers update-oidc` 복구 명령, 콘솔 Bare URL 포함 확인

### TC-06: Workforce Identity 풀 4대 표준 라벨 주입 검증
- **검증 대상**: `FR-06`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-governance-guard`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-NFR-01: 최소 IAM 권한 및 비파괴 안전성 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 읽기 전용 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실제 마켓플레이스 정책이나 스킬 상태를 변경하지 않고 읽기 진단 및 처방 출력만 수행

### TC-NFR-02: 비대화형 파이프 입력 방어 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환

### TC-NFR-03: 민감 정보 비식별화 및 Bare URL 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명 유지, 실제 IdP 테넌트 정보 및 PII 0건 확인

### TC-NFR-04: 기본 제어 평면 리전(`global`) 규약 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 리포트 리전 참조 검사
- **기대 결과 (Pass 기준)**: Workforce Identity Pools 및 Gemini Enterprise 제어 평면 `global` 리전 표준 적용 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 API 호출 없이 가상 샘플 데이터로 거버넌스 및 WIF 진단 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `--project` | `str` | 자동 감지 | 대상 Google Cloud 프로젝트 ID |
| `--ge-app-id` | `str` | `GE_APP_ID` 또는 `default-enterprise-agent-app` | Gemini Enterprise App 인스턴스 ID |
| `--json` | `bool` (플래그) | `False` | 진단 결과를 JSON 포맷으로 표준 출력 |

### 테스트 조합 호출 예시

```bash
# 1. 특정 프로젝트와 GE App 인스턴스 대상 3대 거버넌스 실시간 감사
python diagnose.py --project my-gcp-project --ge-app-id prod-ge-app

# 2. 정기 보안 감사 파이프라인 연동용 JSON 포맷 출력
python diagnose.py --ge-app-id prod-ge-app --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 모의 마켓플레이스, 스킬, WIF 클레임 누락 시뮬레이션 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-06**, **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID, IdP 테넌트 정보, PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

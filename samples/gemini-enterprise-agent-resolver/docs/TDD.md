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

# 테스트 설계서 (TDD): Gemini Enterprise 크로스 조직 커스텀 에이전트 연동 및 조직 정책 진단기 (`gemini-enterprise-agent-resolver`)

본 문서는 `gemini-enterprise-agent-resolver`의 기능 요구 사항(`FR-01`~`FR-07`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-07`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--ge-project`, `--agent-project`, `--engine-id`, `--json`, `-p`/`--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 Cross-Org 4대 관문(조직 계보/DRS, 서비스 에이전트 IAM, Agent Engine 식별자, VPC-SC) 진단과 복구 명령어 생성을 1초 이내에 검증한다.
- **JSON 출력 및 비식별화 검증**: `--json` 파이프라인 호환, 비대화형 실행 무정지 및 가명 프로젝트(`sample-ge-project`, `sample-agent-project`) 유지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **FR-01** (계층형 설정 및 양측 프로젝트/엔진 파싱) | **TC-01** | `--help` 및 `--ge-project`/`--agent-project`/`--engine-id` 파싱 확인 |
| **FR-02** (조직 부모 계보 및 DRS 정책 감사) | **TC-02** | Cross-Org 계보 및 `allowedPolicyMemberDomains` 판정 확인 |
| **FR-03** (IAM 바인딩, Agent Engine 식별자, VPC-SC 진단) | **TC-03** | `roles/aiplatform.user`, 식별자 및 VPC-SC 경계 판정 확인 |
| **FR-04** (`--dry-run` 시뮬레이션 스모크 모드) | **TC-04** | 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 확인 |
| **FR-05** (`--json` 구조화 표준 출력) | **TC-05** | `--dry-run --json` 유효한 JSON 파싱 및 4대 상태 필드 확인 |
| **FR-06** (복구 CLI, 콘솔 Bare URL 및 `report.md` 생성) | **TC-06** | IAM/DRS 복구 명령, 콘솔 Bare URL 및 `report.md` 저장 확인 |
| **FR-07** (연동 리소스 처방 4대 표준 라벨 주입) | **TC-07** | 처방 명령어 내 4대 표준 라벨 플래그 포함 확인 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **NFR-01** (최소 IAM 권한 준수) | **TC-NFR-01** | 읽기 전용 실행 및 실제 IAM/조직 정책 미변경 확인 |
| **NFR-02** (비대화형 환경 호환성) | **TC-NFR-02** | 빈 표준 입력 파이프에서 입력 대기 없이 종료 확인 |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-NFR-03** | 가명(`sample-ge-project`/`sample-agent-project`) 유지 및 PII 0건 확인 |
| **NFR-04** (기본 리전 규약 준수) | **TC-NFR-04** | Gemini/Vertex AI `global` 및 일반 인프라 `asia-northeast3` 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 환경 설정 및 교차 프로젝트, 엔진 ID 커스텀 옵션 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help && python diagnose.py --dry-run --ge-project proj-ge-portal --agent-project proj-custom-agent --engine-id 1234567890123456789`
- **기대 결과 (Pass 기준)**: 7개 CLI 옵션 정상 출력 및 지정 양측 프로젝트와 Agent Engine ID가 리포트에 반영

### TC-02: 크로스 조직 계보 및 도메인 제한 공유(DRS) 정책 감사 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 양측 부모 조직 차이 감지 및 `constraints/iam.allowedPolicyMemberDomains` 차단 판정 출력

### TC-03: 서비스 에이전트 IAM, Agent Engine 식별자 및 VPC-SC 경계 진단 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: GE 서비스 에이전트의 `roles/aiplatform.user` 바인딩, Agent Engine 식별자 및 VPC-SC 항목 `PASS`/`WARN`/`CRITICAL` 등급 출력

### TC-04: 가상 실행(`--dry-run`) 시뮬레이션 스모크 모드 속도 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 GCP API 호출 없이 1초 내 종료 코드 `0` 반환

### TC-05: 자동화 파이프라인용 JSON 구조화 출력 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 4대 점검 관문 상태 필드 포함

### TC-06: 복구 처방 명령어, 콘솔 가이드 및 `report.md` 생성 검증
- **검증 대상**: `FR-06`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `report.md` 생성 및 IAM 바인딩, DRS 예외 복구 CLI와 콘솔 Bare URL 포함 확인

### TC-07: 에이전트 연동 리소스 4대 표준 라벨 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-agent-resolver`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-NFR-01: 최소 IAM 권한 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 읽기 전용 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실제 IAM 바인딩이나 조직 정책 변경 없이 읽기 진단 및 복구 명령어 안내만 수행

### TC-NFR-02: 비대화형 파이프 입력 방어 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환

### TC-NFR-03: 민감 정보 비식별화 및 보안 규약 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-06** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: `sample-ge-project`, `sample-agent-project` 가명 유지 및 실환경 프로젝트 ID, PII 0건 확인

### TC-NFR-04: 기본 리전 규약 준수 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: `LOCATION` 환경 변수 미설정 상태
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: Gemini Enterprise 및 Vertex AI 기본 리전 `global`과 일반 인프라 기본 리전 `asia-northeast3` 표준 적용 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 실제 GCP 호출 없이 가상 샘플 데이터로 Cross-Org 연동을 진단한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `-p`, `--project` | `str` | `None` | 대상 GCP 프로젝트 ID(Gemini Enterprise 프로젝트 지정). |
| `--agent-project` | `str` | `sample-agent-project` (`AGENT_PROJECT_ID`) | 커스텀 에이전트가 호스팅된 Agent Engine 프로젝트 ID. |
| `--engine-id` | `str` | `8492049182740192841` (`REASONING_ENGINE_ID`) | Agent Engine 고유 리소스 ID. |
| `--ge-project` | `str` | `None` (`GE_PROJECT_ID`) | Gemini Enterprise 웹 앱 프로젝트 ID. |
| `--json` | flag (`bool`) | `False` | 진단 결과를 JSON 포맷으로 표준 출력한다. |

### 테스트 조합 호출 예시

```bash
# 1. 크로스 프로젝트/크로스 조직 연동 정밀 진단
python diagnose.py --ge-project proj-ge-portal --agent-project proj-custom-agent --engine-id 1234567890123456789

# 2. 자동화 검증용 JSON 출력
python diagnose.py --dry-run --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-ge-project`, `sample-agent-project`) 및 모의 Agent Engine ID(`8492049182740192841`)를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-07**, **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

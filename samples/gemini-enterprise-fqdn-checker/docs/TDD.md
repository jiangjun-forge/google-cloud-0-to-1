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

# 테스트 설계서 (TDD): Gemini Enterprise 사내망 방화벽 FQDN 연결 진단기 (`gemini-enterprise-fqdn-checker`)

본 문서는 `gemini-enterprise-fqdn-checker`의 기능 요구 사항(`FR-01`~`FR-06`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-06`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--category`, `--timeout`, `--json`, `-p`/`--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 소켓 통신 없이 모의 방화벽 차단 시나리오로 카테고리별 DNS/TLS 판정, 방화벽 허용 명세 및 `report.md` 생성을 1초 이내에 검증한다.
- **JSON 출력 및 무권한 호환성 검증**: `--json` 자동화 출력, Zero IAM 로컬 실행 및 비대화형 파이프 무정지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **FR-01** (계층형 설정 및 카테고리, 타임아웃 파싱) | **TC-01** | `--help` 및 `--category`/`--timeout` 파싱 확인 |
| **FR-02** (병렬 DNS 해석 및 TCP 443 TLS 프로브) | **TC-02** | 4대 범주 Exact FQDN `PASS`/`FAIL` 및 RTT 출력 확인 |
| **FR-03** (`--dry-run` 모의 차단 시뮬레이션 모드) | **TC-03** | 외부 통신 없이 1초 내 종료 코드 `0` 반환 확인 |
| **FR-04** (`--json` 구조화 표준 출력) | **TC-04** | `--dry-run --json` 유효한 JSON 파싱 및 배열 확인 |
| **FR-05** (SWG/NGFW 허용 명세 및 `report.md` 저장) | **TC-05** | `report.md` 생성 및 SWG/방화벽 허용 명령 포함 확인 |
| **FR-06** (방화벽 CLI 4대 표준 라벨 주입) | **TC-06** | 방화벽 허용 명령어 내 4대 표준 라벨 포함 확인 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **NFR-01** (무권한 로컬 실행 및 최소 권한 분리) | **TC-NFR-01** | Zero IAM 로컬 실행 및 클라우드 자원 미변경 확인 |
| **NFR-02** (비대화형 환경 호환성 및 타임아웃 방어) | **TC-NFR-02** | 빈 표준 입력 파이프에서 입력 대기 없이 종료 확인 |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-NFR-03** | 가명(`sample-project-id`) 유지, 내부 IP 및 PII 0건 확인 |
| **NFR-04** (기본 리전 규약 준수) | **TC-NFR-04** | 후속 VPC 네트워크 기본 리전 `asia-northeast3` 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 환경 설정 및 카테고리, 타임아웃 커스텀 옵션 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help && python diagnose.py --dry-run --category "Core API" --timeout 3.0`
- **기대 결과 (Pass 기준)**: 6개 CLI 옵션 정상 출력 및 `Core API` 카테고리 필터, 3.0초 타임아웃 정상 반영

### TC-02: Exact FQDN 병렬 DNS 및 TCP 443 TLS 판정 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 4대 범주 Exact FQDN별 `PASS`/`FAIL` 상태 및 모의 차단 FQDN 판정 표 출력

### TC-03: 가상 실행(`--dry-run`) 시뮬레이션 속도 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 소켓 통신 없이 1초 내 종료 코드 `0` 반환

### TC-04: 자동화 파이프라인용 JSON 구조화 출력 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 카테고리별 FQDN 연결성 배열 포함

### TC-05: 방화벽 허용 명세 및 `report.md` 자동 생성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `report.md` 생성 및 차단 FQDN, SWG 화이트리스트, NGFW `gcloud` 허용 명령어 포함 확인

### TC-06: 방화벽 CLI 4대 표준 라벨 주입 검증
- **검증 대상**: `FR-06`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-fqdn-checker`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-NFR-01: 무권한(Zero IAM) 로컬 실행 및 비파괴 안전성 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 미설정 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: GCP IAM 권한 없이 정상 동작하며 실제 방화벽 규칙이나 클라우드 자원 미변경 확인

### TC-NFR-02: 비대화형 파이프 입력 방어 및 타임아웃 준수 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환

### TC-NFR-03: 민감 정보 비식별화 및 Bare URL 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명 유지, 실제 프로젝트 ID, 내부 IP 및 PII 0건 확인

### TC-NFR-04: 기본 인프라 리전(`asia-northeast3`) 규약 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 방화벽 가이드 검사
- **기대 결과 (Pass 기준)**: 후속 VPC 방화벽 및 네트워크 리소스 가이드에 `asia-northeast3` 기본 리전 표준 적용 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 통신 없이 모의 방화벽 차단 시나리오 진단 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 자동 감지 | 대상 Google Cloud 프로젝트 ID |
| `--category` | `str` (`Core API`, `Auth & Session`, `Static Assets`, `User Content`) | `None` (전체) | 특정 FQDN 카테고리만 한정 진단 |
| `--json` | `bool` (플래그) | `False` | 진단 결과를 JSON 포맷으로 표준 출력 |
| `--timeout` | `float` | `PROBE_TIMEOUT_SECONDS` 또는 `2.0` | 개별 FQDN 소켓 및 TLS 연결 타임아웃 (초 단위) |

### 테스트 조합 호출 예시

```bash
# 1. Core API 카테고리만 3.0초 타임아웃으로 집중 진단
python diagnose.py --category "Core API" --timeout 3.0

# 2. CI/CD 자동 헬스 체크용 JSON 포맷 출력
python diagnose.py --json --timeout 2.0
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 모의 `discoveryengine.clients6.google.com` 차단 시나리오 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-06**, **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID, 내부 IP, PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

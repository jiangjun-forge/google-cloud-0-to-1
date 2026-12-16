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

# 테스트 설계서 (TDD): Gemini Enterprise 도입을 위한 도메인 충돌(`domain_in_use`) 진단기

본 문서는 `gemini-enterprise-domain-resolver`의 기능 요구 사항(`FR-01`~`FR-06`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-06`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `-d`/`--domain`, `-p`/`--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 DNS/Admin API 호출 없이 `example.com` 충돌 모의 데이터(미관리 계정 8명, TXT 미검증)로 도메인 인수 절차와 `report.md` 생성을 1초 이내에 검증한다.
- **비대화형 호환성 및 비식별화 검증**: 파이프 입력 환경 무정지 실행, 실제 기업 도메인 및 PII 미노출, 4대 표준 라벨 포함을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **FR-01** (계층형 설정 및 도메인, 프로젝트 파싱) | **TC-01** | `--help` 및 `-d subsidiary.example.com` 반영 확인 |
| **FR-02** (DNS TXT 조회 및 선점 충돌 판정) | **TC-02** | `domain_in_use` 및 `NOT VERIFIED` 판정 확인 |
| **FR-03** (소유권 인수 및 계정 통합 콘솔 가이드) | **TC-03** | Cloud Identity Free 및 Google Admin Console 가이드 확인 |
| **FR-04** (`--dry-run` 시뮬레이션 스모크 모드) | **TC-04** | 외부 DNS/Admin 호출 없이 1초 내 종료 코드 `0` 반환 확인 |
| **FR-05** (`report.md` 렌더링 및 덮어쓰기) | **TC-05** | `report.md` 생성 및 충돌 판정, 인수 절차 섹션 확인 |
| **FR-06** (연계 리소스 가이드 4대 표준 라벨 주입) | **TC-06** | 연계 리소스 가이드 내 4대 표준 라벨 플래그 포함 확인 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **NFR-01** (최소 IAM 권한 준수) | **TC-NFR-01** | 읽기 전용 실행 및 외부 DNS/테넌트 미변경 확인 |
| **NFR-02** (비대화형 환경 호환성) | **TC-NFR-02** | 빈 표준 입력 파이프에서 입력 대기 없이 종료 확인 |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-NFR-03** | 가명(`example.com`, `sample-project-id`) 유지 및 PII 0건 확인 |
| **NFR-04** (기본 리전 규약 준수) | **TC-NFR-04** | 일반 클라우드 인프라 기본 리전 `asia-northeast3` 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 환경 설정 및 커스텀 도메인 지정 옵션 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help && python diagnose.py --dry-run -d subsidiary.example.com`
- **기대 결과 (Pass 기준)**: 4개 CLI 옵션 정상 출력 및 지정 도메인(`subsidiary.example.com`)이 진단 대상 헤더에 반영

### TC-02: DNS TXT 검증 및 `domain_in_use` 충돌 판정 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `google-site-verification` 미검증(`NOT VERIFIED`) 및 미관리 계정 선점 충돌(`domain_in_use`) 판정 출력

### TC-03: Cloud Identity Free 인수 및 계정 통합 가이드 출력 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: Cloud Identity Free 테넌트 소유권 인수 절차, 미관리 계정 통합 및 Google Admin Console Bare URL 출력

### TC-04: 가상 실행(`--dry-run`) 시뮬레이션 스모크 모드 속도 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 DNS 및 Admin API 호출 없이 1초 내 종료 코드 `0` 반환

### TC-05: 마크다운 진단 리포트(`report.md`) 자동 생성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `report.md` 생성 및 도메인 충돌 판정, DNS TXT 상태, 인수 체크리스트 섹션 포함 확인

### TC-06: 연계 클라우드 리소스 4대 표준 라벨 주입 검증
- **검증 대상**: `FR-06`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-domain-resolver`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-NFR-01: 최소 IAM 권한 및 비파괴 안전성 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 읽기 전용 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실제 외부 DNS 레코드 수정이나 도메인 소유권 인수 변경 없이 진단 및 가이드 출력만 수행

### TC-NFR-02: 비대화형 파이프 입력 방어 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 기본 도메인(`example.com`)으로 종료 코드 `0` 반환

### TC-NFR-03: 민감 정보 비식별화 및 Bare URL 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: `example.com`, `sample-project-id` 가명 유지, 실제 기업 도메인 및 PII 0건 확인

### TC-NFR-04: 기본 리전 규약(`asia-northeast3`) 준수 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 리포트 리전 참조 검사
- **기대 결과 (Pass 기준)**: 연계 클라우드 인프라 구성 가이드에 `asia-northeast3` 기본 리전 표준 적용 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 실제 DNS/Admin API 호출 없이 모의 도메인 충돌 데이터로 가상 실행한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `-p`, `--project` | `str` | `""` (환경 변수 또는 활성 프로젝트) | 대상 Google Cloud 프로젝트 ID. |
| `-d`, `--domain` | `str` | `example.com` (`TARGET_DOMAIN`) | 점검 대상 기업 도메인명. |

### 테스트 조합 호출 예시

```bash
# 1. 특정 계열사 도메인의 DNS TXT 및 충돌 상태 실시간 진단
python diagnose.py -d subsidiary.example.com -p my-ge-project

# 2. 대화형 마법사로 도메인 및 프로젝트 설정 후 실행
python diagnose.py --config && python diagnose.py
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 도메인(`example.com`), 가명 프로젝트(`sample-project-id`), 미관리 계정 8명 모의 시뮬레이션 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-06**, **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 도메인, 프로젝트 ID, PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

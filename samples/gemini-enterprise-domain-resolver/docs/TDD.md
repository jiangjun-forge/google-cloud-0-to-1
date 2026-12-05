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

본 문서는 `gemini-enterprise-domain-resolver`의 기능 요구 사항(`FR-01`~`FR-05`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-05`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `-d`/`--domain`, `-p`/`--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 DNS/Admin API 호출 없이 `example.com` 충돌 모의 데이터(미관리 계정 8명, TXT 미검증)로 도메인 인수 절차와 `report.md` 생성을 1초 이내에 검증한다.
- **비대화형 호환성 및 비식별화 검증**: 파이프 입력 환경 무정지 실행, 실제 기업 도메인 및 PII 미노출, 4대 표준 라벨 포함을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **TC-01**, **TC-03** | `--help` 및 커스텀 `-d` 도메인 해석 확인 |
| **FR-02** (도메인 선점 충돌 및 DNS TXT 검증 진단) | **TC-02** | `domain_in_use` 및 `NOT VERIFIED` 판정 확인 |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-02** | 1초 내 종료 코드 `0` 반환 및 `report.md` 생성 확인 |
| **FR-04**, **FR-05** (콘솔 인수 절차 및 4대 라벨) | **TC-04** | Admin Console URL, Cloud Identity Free 가이드 및 4대 라벨 확인 |
| **NFR-01**~**NFR-04** (최소 IAM, 비대화형, 비식별화, 라벨) | **TC-02**, **TC-04**, **TC-05** | 비파괴 실행, 비대화형 파이프 호환, 가명화 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 4개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 도메인 충돌 진단 검증
- **검증 대상**: `FR-02`, `FR-03`, `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 1초 내 종료 코드 `0` 반환, `example.com` 충돌 진단, Cloud Identity Free 가이드 출력 및 `report.md` 생성

### TC-03: 커스텀 도메인 지정 옵션 검증
- **검증 대상**: `FR-01`, `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -d subsidiary.example.com`
- **기대 결과 (Pass 기준)**: 커스텀 도메인(`subsidiary.example.com`)이 진단 대상 헤더와 처방에 반영

### TC-04: 4대 표준 라벨링, 콘솔 URL 및 비식별화 감사 검증
- **검증 대상**: `FR-04`, `FR-05`, `NFR-03`, `NFR-04`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 4대 표준 라벨, Admin Console URL 포함 및 실환경 도메인, PII 0건 확인

### TC-05: 비대화형 파이프 입력 방어 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`, `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환 및 외부 DNS/테넌트 미변경 확인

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
  1. **TC-01**~**TC-05** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 도메인, 프로젝트 ID, PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

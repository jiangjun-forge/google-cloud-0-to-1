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

# 테스트 설계서 (TDD): Compute Engine 하드웨어 예약 및 CUD 용량 보장 통합 진단기

본 문서는 `gce-reservation-guard`의 기능 요구 사항(`FR-01`~`FR-07`) 및 비기능 요구 사항(`NFR-01`~`NFR-05`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-07`, `TC-NFR-01`~`TC-NFR-05`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `-d`/`--days`, `-m`/`--machine-families`, `-r`/`--region`, `--json`, `-p`/`--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 스톡아웃 감사 로그 역추적, CUD 대 온디맨드 예약 커버리지 산출, 미제출 `DRAFTING` FR 탐지 및 `report.md` 생성을 1초 이내에 검증한다.
- **JSON 출력 및 비식별화 검증**: `--json` 파이프라인 호환, 비대화형 실행 무정지 및 가명 프로젝트(`sample-project-id`) 유지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **FR-01** (스톡아웃 감사 로그 조회) | **TC-01** | `--dry-run -d 30` 스톡아웃 이벤트 존, 머신 타입 역추적 확인 |
| **FR-02** (CUD 및 온디맨드 Reservation 대조) | **TC-02** | `--dry-run -m g2,a2` 무방비 약정 커버리지 산출 확인 |
| **FR-03** (FR 상태 파싱 및 미제출 식별) | **TC-03** | `--dry-run` `DRAFTING` 상태 FR 탐지 확인 |
| **FR-04** (온디맨드 예약 및 `submit` CLI 생성) | **TC-04** | 예약 생성 및 `future-reservations submit` 처방 명령어 확인 |
| **FR-05** (`report.md` 렌더링 및 저장) | **TC-05** | `report.md` 생성 및 핵심 진단 섹션 포함 확인 |
| **FR-06** (`--json` 표준 출력 직렬화) | **TC-06** | `--dry-run --json` 유효한 JSON 파싱 및 필드 확인 |
| **FR-07** (처방 CLI 4대 표준 라벨 주입) | **TC-07** | 처방 명령어 내 4대 표준 라벨 플래그 포함 확인 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **NFR-01** (최소 IAM 권한 준수) | **TC-NFR-01** | 읽기 전용 실행 및 클라우드 예약 미생성 확인 |
| **NFR-02** (순수 Python 실행 및 가상 모드) | **TC-NFR-02** | `--help` 및 `--dry-run` 1초 내 종료 코드 `0` 반환 확인 |
| **NFR-03** (비대화형 파이프 입력 방어) | **TC-NFR-03** | 빈 표준 입력 파이프에서 무정지 종료 확인 |
| **NFR-04** (민감 정보 비식별화) | **TC-NFR-04** | 가명(`sample-project-id`) 유지 및 실환경 PII 0건 확인 |
| **NFR-05** (기본 리전 규약 준수) | **TC-NFR-05** | 리전 미지정 시 `asia-northeast3` 기본값 적용 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 스톡아웃 감사 로그 조회 검증
- **검증 대상**: `FR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -d 30`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 30일 기간의 `ZONE_RESOURCE_POOL_EXHAUSTED` 발생 존 및 머신 타입 요약 출력

### TC-02: CUD 약정 및 온디맨드 Reservation 대조 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -m g2,a2`
- **기대 결과 (Pass 기준)**: 지정 머신 패밀리(`g2,a2`) 기준 CUD vCPU, Reservation vCPU 커버리지 비율 및 무방비 약정 경고 출력

### TC-03: Future Reservation `DRAFTING` 미제출 식별 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 모의 FR 목록 중 `DRAFTING` 상태 미제출 신청 건이 위험 항목으로 분류되어 출력

### TC-04: 온디맨드 예약 및 FR 제출 처방 명령어 생성 검증
- **검증 대상**: `FR-04`
- **사전 조건**: **TC-03**과 동일 가상 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 온디맨드 예약 생성 CLI 및 `gcloud compute future-reservations submit` 복구 명령어 출력

### TC-05: 마크다운 리포트(`report.md`) 자동 생성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `report.md` 생성 및 스톡아웃 이력, CUD 커버리지, FR 상태, 복구 처방 섹션 포함 확인

### TC-06: 자동화 파이프라인용 JSON 출력 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환 및 표준 출력이 유효한 JSON으로 파싱되며 스톡아웃, CUD, FR 필드 포함

### TC-07: 처방 CLI 4대 표준 라벨 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: 처방 명령어에 `managed-by=google-cloud-0-to-1`, `scenario=gce-reservation-guard`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-NFR-01: 최소 IAM 권한 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 읽기 전용 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실제 클라우드 예약 생성이나 FR 제출 API 변경 호출 없이 읽기 진단과 처방 문자열 출력만 수행

### TC-NFR-02: 순수 Python 실행 및 가상 모드 속도 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help && python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 7개 CLI 옵션 도움말 정상 출력 및 `--dry-run` 1초 내 종료 코드 `0` 반환

### TC-NFR-03: 비대화형 파이프 입력 방어 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 기본 리전과 머신 패밀리를 자동 적용하여 종료 코드 `0` 반환

### TC-NFR-04: 민감 정보 비식별화 및 Bare URL 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명 유지, 실환경 프로젝트 ID 및 개인 식별 정보(PII) 0건 확인

### TC-NFR-05: 기본 리전(`asia-northeast3`) 적용 검증
- **검증 대상**: `NFR-05`
- **사전 조건**: `REGION` 환경 변수 미설정 상태
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 리전 미지정 시 서울 리전(`asia-northeast3`)이 기본 진단 및 처방 리전으로 적용됨을 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 실제 GCP 호출 없이 시뮬레이션 데이터로 가상 진단을 실행한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `-p`, `--project` | `str` | `""` (환경 변수 또는 활성 프로젝트) | 진단 대상 GCP 프로젝트 ID(미지정 시 활성 프로젝트 자동 감지). |
| `-d`, `--days` | `int` | `14` | 스톡아웃 에러 감사 로그 조회 기간(일 단위). |
| `--json` | flag (`bool`) | `False` | 진단 결과를 JSON 형식으로 표준 출력한다. |
| `-m`, `--machine-families` | `str` | `n4,n2,g2,a2` | 점검 대상 머신 패밀리 목록(콤마 구분). |
| `-r`, `--region` | `str` | `asia-northeast3` | 점검 대상 리전. |

### 테스트 조합 호출 예시

```bash
# 1. 최근 30일간 서울 리전 GPU(g2, a2) 용량 보장 진단
python diagnose.py -p my-prod-proj -r asia-northeast3 -m g2,a2 -d 30

# 2. 자동화 파이프라인용 JSON 출력
python diagnose.py --dry-run --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 서울 리전(`asia-northeast3`), 모의 스톡아웃 로그, CUD, `DRAFTING` FR 시뮬레이션 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-07**, **TC-NFR-01**~**TC-NFR-05** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

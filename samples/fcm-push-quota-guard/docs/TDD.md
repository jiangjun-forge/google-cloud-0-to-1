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

# 테스트 설계서 (TDD): FCM 대량 푸시 쿼터 고갈 방어 및 429 쓰로틀링 복원력 진단

본 문서는 `fcm-push-quota-guard`의 기능 요구 사항(`FR-01`~`FR-07`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-07`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-07`)은 `TC-01`~`TC-07`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-04`)은 `TC-NFR-01`~`TC-NFR-04`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 FCM/Cloud Monitoring 호출 없이 모의 데이터(피크 750,000건/분, 할당량 600,000건/분)로 소진율 계산, 4대 복원력 항목 평가, 코드 처방, `report.md` 생성 및 `--json` 출력을 각각 단언한다.
- **읽기 전용 및 비대화형 호환성 검증**: 클라우드 할당량/자원 미변경, 비대화형 파이프 실행 무정지, 서울 리전 기본 배치 및 가명 프로젝트(`sample-project-id`) 유지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (계층형 환경 설정 탐색 및 발송/할당량 파라미터 확정) | **TC-01** | `--help` 6개 옵션 및 커스텀 `--peak-msg-per-min`/`--quota-limit-per-min` 해석 검증 |
| **FR-02** (분당 쿼터 소진율 및 4대 복원력 패턴 등급 평가) | **TC-02** | 소진율 200.0% 재계산, `ACTION_REQUIRED` 판정 및 4대 복원력 항목 평가 검증 |
| **FR-03** (`--dry-run` 외부 무호출 스모크 테스트 모드) | **TC-03** | 외부 FCM/Monitoring API 호출 없이 1초 이내 종료 코드 `0` 완주 검증 |
| **FR-04** (할당량 콘솔 Bare URL 및 토큰 버킷/Full Jitter 코드 생성) | **TC-04** | 할당량 증설 콘솔 URL 및 속도 제한/지수 백오프 코드 템플릿 출력 검증 |
| **FR-05** (`report.md` 표준 마크다운 리포트 자동 덮어쓰기) | **TC-05** | 스크립트 디렉터리 절대 경로 `report.md` 자동 생성 및 갱신 검증 |
| **FR-06** (`--json` 구조화 JSON 표준 출력) | **TC-06** | `--json` 표준 출력 유효 JSON 파싱 및 핵심 필드 포함 검증 |
| **FR-07** (발송 백엔드 및 모니터링 가이드 내 4대 표준 라벨 주입) | **TC-07** | 출력 및 `report.md` 내 4대 표준 라벨 플래그 포함 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (읽기 전용 최소 IAM 권한 준수) | **TC-NFR-01** | 진단 실행 중 프로젝트 할당량 및 클라우드 자원 미변경 검증 |
| **NFR-02** (비대화형 환경 무정지 호환성) | **TC-NFR-02** | 파이프 비대화형 입력(`echo ""`) 시 입력 대기 없이 종료 코드 `0` 반환 검증 |
| **NFR-03** (민감 정보 및 실환경 프로젝트 비식별화) | **TC-NFR-03** | `sample-project-id` 가명 유지 및 실환경 프로젝트 ID, PII 0건 검증 |
| **NFR-04** (서울 리전 기본 발송 백엔드 배치) | **TC-NFR-04** | 발송 백엔드 가이드의 `asia-northeast3` 기본 리전 반영 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 CLI 옵션 계약 및 파라미터 해석 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0`을 반환하며 6개 CLI 옵션(`--dry-run`, `--config`, `--project-id`, `--json`, `--peak-msg-per-min`, `--quota-limit-per-min`)과 기본값이 정상 출력된다.

### TC-02: 분당 쿼터 소진율 및 4대 복원력 패턴 등급 평가 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --peak-msg-per-min 1200000 --quota-limit-per-min 600000`
- **기대 결과 (Pass 기준)**: 소진율 200.0% 재계산, 증설 권고치, `ACTION_REQUIRED` 상태 및 4대 복원력 항목 평가가 출력된다.

### TC-03: 외부 무호출 가상 실행(`--dry-run`) 스모크 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 미구성 또는 오프라인 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 FCM 및 Cloud Monitoring API 호출 없이 1초 이내에 종료 코드 `0`으로 완료된다.

### TC-04: 할당량 증설 콘솔 Bare URL 및 복원력 코드 처방 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: Google Cloud 할당량 콘솔 Bare URL과 토큰 버킷 속도 제한기, Full Jitter 지수 백오프 코드 템플릿이 출력된다.

### TC-05: 마크다운 진단 리포트(`report.md`) 자동 생성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 파일 확인
- **기대 결과 (Pass 기준)**: 스크립트 디렉터리 절대 경로에 4대 복원력 진단 표와 처방전이 담긴 `report.md`가 자동 생성(덮어쓰기)된다.

### TC-06: `--json` 구조화 JSON 표준 출력 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 진단 상태, 소진율 및 4대 복원력 항목 필드를 포함한다.

### TC-07: 4대 표준 리소스 라벨링 주입 검증
- **검증 대상**: `FR-07`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=fcm-push-quota-guard`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 누락 없이 포함된다.

### TC-NFR-01: 읽기 전용 최소 IAM 권한 및 비파괴 실행 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실행 중 프로젝트 할당량 상향 또는 클라우드 리소스 변경 API를 일절 호출하지 않는다.

### TC-NFR-02: 비대화형 파이프 입력 무정지 실행 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `not sys.stdin.isatty()` 감지 시 대화형 선택기를 우회해 입력 대기(Hang) 없이 종료 코드 `0`을 반환한다.

### TC-NFR-03: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명이 유지되며 실환경 프로젝트 ID 및 실명 PII가 0건임을 확인한다.

### TC-NFR-04: 서울 리전(`asia-northeast3`) 기본 발송 백엔드 배치 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `report.md` 및 가이드 리전 설정 검토
- **기대 결과 (Pass 기준)**: 연계 발송 백엔드 및 모니터링 리소스 가이드가 서울 리전(`asia-northeast3`)을 기본값으로 안내한다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 모의 데이터를 활용하여 실제 호출 없이 진단 로직을 사전 검증한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `--project-id` | `str` | `""` (환경 변수 또는 활성 프로젝트) | 진단 대상 GCP 프로젝트 ID(Firebase 프로젝트, 미지정 시 활성 프로젝트 자동 감지). |
| `--json` | flag (`bool`) | `False` | 진단 결과를 JSON 형식으로 표준 출력한다. |
| `--peak-msg-per-min` | `int` | `750000` | 피크 시 분당 푸시 발송 시도량. |
| `--quota-limit-per-min` | `int` | `600000` | 현재 프로젝트의 분당 다운스트림 메시지 할당량. |

### 테스트 조합 호출 예시

```bash
# 1. 특정 프로젝트의 피크 120만 건/분 시나리오 진단
python diagnose.py --project-id my-firebase-proj --peak-msg-per-min 1200000 --quota-limit-per-min 600000

# 2. CI/CD 자동화 파이프라인용 JSON 출력
python diagnose.py --dry-run --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 피크 750,000건/분 및 할당량 600,000건/분 시뮬레이션 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-07** 및 **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

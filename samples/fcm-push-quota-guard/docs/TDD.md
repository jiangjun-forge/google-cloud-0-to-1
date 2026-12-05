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

본 문서는 `fcm-push-quota-guard`의 기능 요구 사항(`FR-01`~`FR-04`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--peak-msg-per-min`, `--quota-limit-per-min`, `--json`, `--project-id` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 FCM/Cloud Monitoring 호출 없이 모의 데이터(피크 750,000건/분, 할당량 600,000건/분)로 4대 복원력 항목 진단과 `report.md` 생성을 1초 이내에 검증한다.
- **자동화 JSON 출력 및 비대화형 호환성 검증**: `--json` 파이프라인 호환, 비대화형 실행 무정지 및 가명 프로젝트(`sample-project-id`) 유지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **TC-01**, **TC-03** | `--help` 및 커스텀 `--peak-msg-per-min`/`--quota-limit-per-min` 확인 |
| **FR-02** (FCM 다운스트림 쿼터 및 4대 복원력 진단) | **TC-02**, **TC-03** | 소진율 125% `CRITICAL` 및 4대 항목 평가 확인 |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-02**, **TC-04** | 1초 내 종료 코드 `0`, `report.md` 및 `--json` 구조화 출력 확인 |
| **FR-04** (콘솔 조치 가이드 및 4대 표준 라벨) | **TC-05** | 할당량 콘솔 Bare URL, 토큰 버킷/Full Jitter 코드 및 4대 라벨 확인 |
| **NFR-01**~**NFR-04** (최소 IAM, 비대화형, 비식별화, 라벨) | **TC-02**, **TC-05**, **TC-06** | 비파괴 실행, 비대화형 파이프 호환, 가명화 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 6개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 4대 복원력 진단 검증
- **검증 대상**: `FR-02`, `FR-03`, `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 1초 내 종료 코드 `0` 반환, `ACTION_REQUIRED` 판정, 4대 복원력 항목 출력 및 `report.md` 생성

### TC-03: 피크 발송량 및 쿼터 한도 커스텀 옵션 검증
- **검증 대상**: `FR-01`, `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --peak-msg-per-min 1200000 --quota-limit-per-min 600000`
- **기대 결과 (Pass 기준)**: 소진율 200.0% 재계산 및 증설 권고치 반영 확인

### TC-04: JSON 구조화 출력 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 표준 출력이 유효한 JSON으로 파싱되며 진단 상태 및 4대 항목 필드 포함

### TC-05: 4대 표준 라벨링, 콘솔 URL 및 비식별화 감사 검증
- **검증 대상**: `FR-04`, `NFR-03`, `NFR-04`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 4대 표준 라벨, 할당량 콘솔 URL 포함 및 실환경 프로젝트 ID, PII 0건 확인

### TC-06: 비대화형 파이프 입력 방어 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`, `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환 및 클라우드 자원 미변경 확인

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
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

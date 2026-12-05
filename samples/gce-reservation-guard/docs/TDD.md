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

본 문서는 `gce-reservation-guard`의 기능 요구 사항(`FR-01`~`FR-04`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `-d`/`--days`, `-m`/`--machine-families`, `-r`/`--region`, `--json`, `-p`/`--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 스톡아웃 감사 로그 역추적, CUD 대 온디맨드 예약 커버리지 산출, 미제출 `DRAFTING` FR 탐지 및 `report.md` 생성을 1초 이내에 검증한다.
- **JSON 출력 및 비식별화 검증**: `--json` 파이프라인 호환, 비대화형 실행 무정지 및 가명 프로젝트(`sample-project-id`) 유지를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (스톡아웃 감사 로그 분석) | **TC-02**, **TC-03** | `--dry-run` 및 `-d`/`-m` 커스텀 범위 스톡아웃 요약 확인 |
| **FR-02** (CUD 약정 및 온디맨드 Reservation 대조) | **TC-02** | 무방비 약정(Unreserved CUD) 커버리지 산출 확인 |
| **FR-03** (Future Reservation 미제출 탐지) | **TC-02**, **TC-04** | `DRAFTING` 상태 검출 및 `submit` CLI 생성 확인 |
| **FR-04** (마크다운 리포트 및 4대 라벨 적용) | **TC-02**, **TC-05** | `report.md` 생성, `--json` 출력 및 4대 라벨 확인 |
| **NFR-01**~**NFR-04** (최소 IAM, 가상 모드, 비식별화, 라벨) | **TC-01**, **TC-02**, **TC-05**, **TC-06** | 비파괴 실행, 비대화형 파이프 호환, 가명화 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 7개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 용량 고갈 진단 검증
- **검증 대상**: `FR-01`~`FR-04`, `NFR-02`, `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 1초 내 종료 코드 `0` 반환, 스톡아웃, CUD 커버리지, `DRAFTING` FR 진단 및 `report.md` 생성

### TC-03: 리전, 머신 패밀리 및 조회 기간 커스텀 옵션 검증
- **검증 대상**: `FR-01`, `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -r asia-northeast3 -m g2,a2 -d 30`
- **기대 결과 (Pass 기준)**: 지정 리전, GPU 머신 패밀리(`g2,a2`) 및 30일 기간 파라미터 반영 확인

### TC-04: Future Reservation 제출 및 온디맨드 예약 처방 검증
- **검증 대상**: `FR-03`, `FR-04`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `gcloud compute future-reservations submit` 명령어 및 온디맨드 예약 생성 CLI 포함

### TC-05: JSON 출력, 4대 표준 라벨링 및 비식별화 검증
- **검증 대상**: `FR-04`, `NFR-03`, `NFR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --json`
- **기대 결과 (Pass 기준)**: 유효한 JSON 표준 출력, 4대 표준 라벨 포함 및 실환경 프로젝트 ID, PII 0건 확인

### TC-06: 비대화형 파이프 입력 방어 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`, `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환 및 클라우드 예약 미생성 확인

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
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

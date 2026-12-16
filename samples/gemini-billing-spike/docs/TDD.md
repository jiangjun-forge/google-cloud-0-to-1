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

# 테스트 설계서 (TDD): Gemini API 비용 급증 원인 진단 (`gemini-billing-spike`)

본 문서는 `gemini-billing-spike`의 기능 요구 사항(`FR-01`~`FR-06`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR/NFR -> TC`), 테스트 케이스(`TC-01`~`TC-06`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `-d`/`--days`, `-p`/`--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 Cloud Monitoring 호출 없이 내장 시뮬레이션 시계열(148,250건)로 자격 증명별 점유율 집계, 이상 징후 판정 및 `report.md` 생성을 1초 이내에 검증한다.
- **비대화형 호환성 및 비식별화 검증**: 파이프 입력 환경 무정지 실행, 실제 프로젝트 ID 및 API 키 미노출, 4대 표준 라벨 포함을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **FR-01** (계층형 설정 및 조회 기간 파싱) | **TC-01** | `--help` 및 `-d 7` 커스텀 조회 기간 반영 확인 |
| **FR-02** (`serviceruntime` 자격 증명별 점유율 집계) | **TC-02** | `apikey:` 대 `serviceAccount:` 점유율 및 상위 메서드 확인 |
| **FR-03** (차단 처방 명령어 및 콘솔 Bare URL 생성) | **TC-03** | API 키 삭제/제한 CLI 및 콘솔 Bare URL 포함 확인 |
| **FR-04** (`--dry-run` 시뮬레이션 스모크 모드) | **TC-04** | 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 확인 |
| **FR-05** (`report.md` 렌더링 및 덮어쓰기) | **TC-05** | `report.md` 생성 및 자격 증명별 집계 표 포함 확인 |
| **FR-06** (예산 알림 및 로깅 가이드 4대 라벨 주입) | **TC-06** | 처방 명령어 내 4대 표준 라벨 플래그 포함 확인 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :---: | :--- |
| **NFR-01** (최소 IAM 권한 준수) | **TC-NFR-01** | 읽기 전용 실행 및 실제 API 키 미변경 확인 |
| **NFR-02** (비대화형 환경 호환성) | **TC-NFR-02** | 빈 표준 입력 파이프에서 입력 대기 없이 종료 확인 |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-NFR-03** | 가명(`sample-project-id`) 유지, 실제 API 키 및 PII 0건 확인 |
| **NFR-04** (기본 리전 규약 준수) | **TC-NFR-04** | Gemini `global` 및 일반 인프라 `asia-northeast3` 기준 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 환경 설정 및 조회 기간 커스텀 옵션 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help && python diagnose.py --dry-run -d 7`
- **기대 결과 (Pass 기준)**: 4개 CLI 옵션 정상 출력 및 지정 조회 기간(`7`일)이 헤더와 분석 범위에 반영

### TC-02: 자격 증명별 호출 점유율 및 상위 메서드 집계 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `apikey:`, `serviceAccount:`, `oauth2:` 점유율(%) 및 `GenerateContent`/`StreamGenerateContent` 상위 메서드 집계 출력

### TC-03: 이상 자격 증명 차단 처방 및 콘솔 조치 URL 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 80% 이상 집중된 유출 의심 자격 증명 차단 CLI 명령어와 Google Cloud Console Bare URL 출력

### TC-04: 가상 실행(`--dry-run`) 스모크 모드 속도 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 Cloud Monitoring 호출 없이 148,250건 모의 시계열 분석이 1초 내 종료 코드 `0` 반환

### TC-05: 마크다운 리포트(`report.md`) 자동 생성 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 샘플 디렉터리 쓰기 권한
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: `report.md` 생성 및 자격 증명별 점유율 표, 상위 메서드, 차단 가이드 섹션 포함 확인

### TC-06: 재발 방지 리소스 4대 표준 라벨 주입 검증
- **검증 대상**: `FR-06`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 라벨 검사
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-billing-spike`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨 포함 확인

### TC-NFR-01: 최소 IAM 권한 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: 읽기 전용 실행 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: API 키 삭제나 정책 변경을 자동 집행하지 않고 읽기 진단과 처방 안내만 수행

### TC-NFR-02: 비대화형 파이프 입력 방어 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 기본 조회 기간(90일)으로 종료 코드 `0` 반환

### TC-NFR-03: 민감 정보 비식별화 및 보안 규약 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 보안 스캔
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명 유지, 실제 프로젝트 ID, 실제 API 키 및 PII 0건 확인

### TC-NFR-04: 기본 리전 규약 준수 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: **TC-05** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 리포트 리전 참조 검사
- **기대 결과 (Pass 기준)**: Gemini API 호출 리전 `global` 및 일반 인프라 기본 리전 `asia-northeast3` 표준 적용 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 실제 GCP 호출 없이 가상 샘플 데이터로 진단 리포트를 출력하는 모의 가상 실행 모드. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `-p`, `--project` | `str` | 환경 변수 또는 `gcloud` 기본 프로젝트 | 분석 대상 GCP 프로젝트 ID. |
| `-d`, `--days` | `int` | `90` | Cloud Monitoring 시계열 분석 조회 기간(일 단위). |

### 테스트 조합 호출 예시

```bash
# 1. 특정 프로젝트의 최근 7일간 비용 급증 주체 역추적
python diagnose.py -p my-ai-project -d 7

# 2. 기본 활성 프로젝트의 최근 30일간 호출 점유율 분석
python diagnose.py --days 30
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 모의 `serviceruntime` 148,250건 시계열 데이터를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-06**, **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID, 실제 API 키, PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

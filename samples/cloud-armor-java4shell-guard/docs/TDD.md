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

# 테스트 설계서 (TDD): Cloud Armor 기반 Java4Shell (CVE-2026-114938) 가상 패치 및 노출 진단기

본 문서는 `cloud-armor-java4shell-guard`의 기능 요구 사항(`FR-01`~`FR-08`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 계층형(1:N)으로 검증하기 위한 테스트 전략, 추적성 매핑(`FR -> TC`, `NFR -> TC`), 테스트 케이스(`TC-01`~`TC-08`, `TC-NFR-01`~`TC-NFR-04`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 시스템 아키텍처와 기능 및 비기능 설계는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **계층형 추적 검증 원칙 (`FR/NFR -> TC`, `1:N`)**: 모든 기능 요구 사항(`FR-01`~`FR-08`)은 `TC-01`~`TC-08`로, 모든 비기능 요구 사항(`NFR-01`~`NFR-04`)은 `TC-NFR-01`~`TC-NFR-04`로 독립 검증하며, `tests/` 스위트에서 전체 `TC` 집합 이상을 실행한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 모의 워크로드(AVX-512 VBMI 계열) 및 Cloud Armor 정책(`prod-java-waf-policy`)으로 워크로드 식별, 정책 연결/64KB 점검, 4대 CEL 함정 검출, 배포 순서 CLI 및 `report.md` 생성을 각각 단언한다.
- **읽기 전용 보안 경계 및 비대화형 호환성 검증**: 비파괴 조회 원칙, `sample-project-id` 가명화, 서울 리전 기본 배치 및 파이프 환경에서의 무정지 실행을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **FR-01** (계층형 환경 설정 탐색 및 정책 자동 확정) | **TC-01** | `--help` 6개 옵션 및 커스텀 `--policy`/`--backend-service` 파라미터 해석 검증 |
| **FR-02** (Compute Engine, GKE, Cloud Run 노출 현황 진단) | **TC-02** | AVX-512 VBMI 머신 시리즈 및 `JDK_JAVA_OPTIONS` 미완화 워크로드 식별 검증 |
| **FR-03** (External ALB 정책 연결 및 64KB 검사 상한 감사) | **TC-03** | Backend Service 선연결 및 `request-body-inspection-size=64KB` 감사 검증 |
| **FR-04** (Custom CEL 4대 함정 패턴 정적 검출) | **TC-04** | `base64Decode` 우회, `.urlDecode()` 오탐, Form 미분리, 캡처 그룹 검출 검증 |
| **FR-05** (`--dry-run` 외부 무호출 스모크 테스트 모드) | **TC-05** | 외부 GCP API 호출 없이 1초 이내 종료 코드 `0` 완주 검증 |
| **FR-06** (`--preview` 선배포, Enforce 전환 및 `UseAVX=2` 처방) | **TC-06** | 단계별 WAF 배포 CLI(`--preview`/`--no-preview`) 및 `UseAVX=2` 처방 출력 검증 |
| **FR-07** (`report.md` 표준 마크다운 리포트 자동 덮어쓰기) | **TC-07** | 스크립트 디렉터리 절대 경로 `report.md` 자동 생성 및 갱신 검증 |
| **FR-08** (테스트 리소스 가이드 내 4대 표준 라벨 주입) | **TC-08** | Cloud Armor 및 백엔드 테스트 명령어 내 4대 표준 라벨 포함 검증 |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 | 단일 검증 대상 (1 TC = 1 Atomic Concern) |
| :--- | :---: | :--- |
| **NFR-01** (읽기 전용 최소 IAM 권한 준수) | **TC-NFR-01** | 진단 실행 중 Cloud Armor 정책 및 워크로드 미변경 검증 |
| **NFR-02** (비대화형 환경 무정지 호환성) | **TC-NFR-02** | 파이프 비대화형 입력(`echo ""`) 시 입력 대기 없이 종료 코드 `0` 반환 검증 |
| **NFR-03** (민감 정보 및 실환경 프로젝트 비식별화) | **TC-NFR-03** | `sample-project-id` 가명 적용 및 실환경 프로젝트 ID, IP, PII 0건 검증 |
| **NFR-04** (서울 리전 기본 워크로드 점검 배치) | **TC-NFR-04** | `-r asia-northeast3` 기본 리전 적용 및 출력 반영 검증 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~, TC-NFR-01~)

### TC-01: 계층형 CLI 옵션 계약 및 정책 파라미터 해석 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help` 및 `python diagnose.py --dry-run --policy prod-java-waf-policy --backend-service java-api-backend`
- **기대 결과 (Pass 기준)**: `--help`로 6개 CLI 옵션이 출력되며, 지정된 정책명과 Backend Service 파라미터가 리포트 헤더에 정상 반영된다.

### TC-02: AVX-512 VBMI 노출 워크로드 식별 검증
- **검증 대상**: `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 모의 Java 워크로드 3건 중 AVX-512 VBMI 해당 및 `JDK_JAVA_OPTIONS` 미완화 대상 2건이 정확히 식별되어 출력된다.

### TC-03: External ALB Backend Service 연결 및 64KB 본문 상한 감사 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: Backend Service의 Security Policy 연결 여부와 `request-body-inspection-size=64KB` 미충족 상태가 리포트에 명확히 판정된다.

### TC-04: Cloud Armor Custom CEL 4대 함정 정적 감사 검증
- **검증 대상**: `FR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `base64Decode() == ''` 우회, `.urlDecode()` 오탐, Form 본문 미분리, 정규식 캡처 그룹 결함이 `FAIL`/`WARN`으로 정확히 검출된다.

### TC-05: 외부 무호출 가상 실행(`--dry-run`) 스모크 검증
- **검증 대상**: `FR-05`
- **사전 조건**: GCP 인증 미구성 또는 오프라인 환경
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 GCP API 호출 없이 1초 이내에 종료 코드 `0`을 반환한다.

### TC-06: 순서 보장 WAF 배포 CLI 및 `UseAVX=2` 근본 처방 출력 검증
- **검증 대상**: `FR-06`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: Backend Service 선연결, `request-body-inspection-size=64KB`, `--preview` 선배포 후 `--no-preview` 전환 명령과 `JDK_JAVA_OPTIONS="-XX:+IgnoreUnrecognizedVMOptions -XX:UseAVX=2"` 처방이 출력된다.

### TC-07: 마크다운 진단 리포트(`report.md`) 자동 생성 검증
- **검증 대상**: `FR-07`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 파일 확인
- **기대 결과 (Pass 기준)**: 스크립트 디렉터리 절대 경로에 노출 워크로드, CEL 감사 표 및 복구 처방을 담은 `report.md`가 자동 생성(덮어쓰기)된다.

### TC-08: 4대 표준 리소스 라벨링 주입 검증
- **검증 대상**: `FR-08`
- **사전 조건**: **TC-07** 선행 완료
- **실행 명령**: `report.md` 및 가이드 명령어 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=cloud-armor-java4shell-guard`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨이 누락 없이 포함된다.

### TC-NFR-01: 읽기 전용 최소 IAM 권한 및 비파괴 실행 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: Cloud Armor 정책 변경 또는 워크로드 업데이트 API를 호출하지 않고 읽기 전용 진단만 수행한다.

### TC-NFR-02: 비대화형 파이프 입력 무정지 실행 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: `not sys.stdin.isatty()` 감지 시 대화형 입력을 우회해 입력 대기(Hang) 없이 종료 코드 `0`으로 종료한다.

### TC-NFR-03: 실환경 프로젝트 ID 및 PII 비식별화 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: **TC-07** 선행 완료
- **실행 명령**: `report.md` 및 표준 출력 텍스트 감사
- **기대 결과 (Pass 기준)**: `sample-project-id` 가명이 일관되게 사용되며 실환경 프로젝트 ID, 실제 도메인, IP, PII가 0건임을 확인한다.

### TC-NFR-04: 서울 리전(`asia-northeast3`) 기본 배치 준수 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -r asia-northeast3`
- **기대 결과 (Pass 기준)**: 기본 점검 리전 `asia-northeast3`가 터미널 출력과 `report.md`에 정확히 반영된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 GCP API 호출 없이 모의 데이터로 진단 시뮬레이션을 실행한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 점검 대상 GCP 프로젝트 ID를 지정한다. |
| `--backend-service` | `str` | `BACKEND_SERVICE` 또는 자동 감지 | 점검 대상 External ALB Backend Service 이름을 지정한다. |
| `--policy` | `str` | `CLOUD_ARMOR_POLICY` 또는 자동 감지 | 점검 대상 Cloud Armor Security Policy 이름을 지정한다. |
| `-r`, `--region` | `str` | `asia-northeast3` | 워크로드 점검 대상 리전을 지정한다. |

### 테스트 조합 호출 예시

```bash
# 1. 특정 프로젝트의 서울 리전 워크로드 및 지정 WAF 정책 교차 진단
python diagnose.py -p my-prod-project -r asia-northeast3 --policy prod-java-waf-policy

# 2. 특정 External ALB Backend Service 연결 정합성 및 64KB 본문 검사 설정 감사
python diagnose.py -p my-prod-project --policy prod-java-waf-policy --backend-service java-api-backend
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 가명 프로젝트(`sample-project-id`), 모의 Java 워크로드 3건, `prod-java-waf-policy` 모의 CEL 규칙을 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-08** 및 **TC-NFR-01**~**TC-NFR-04** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

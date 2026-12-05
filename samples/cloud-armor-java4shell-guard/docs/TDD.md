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

본 문서는 `cloud-armor-java4shell-guard`의 기능 요구 사항(`FR-01`~`FR-05`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--policy`, `--backend-service`, `-r`/`--region`, `-p`/`--project` 인자 파싱 정합성을 검증한다.
- **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 GCP API 호출 없이 모의 워크로드(AVX-512 VBMI 계열) 및 Cloud Armor 정책(`prod-java-waf-policy`)으로 4대 CEL 함정 검출과 순서 보장 배포 CLI 생성을 검증한다.
- **읽기 전용 보안 경계 및 비대화형 호환성 검증**: 비파괴 조회 원칙, `sample-project-id` 가명화 및 파이프/CI 환경에서의 무정지 실행을 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 대상 정책 자동 탐지) | **TC-01**, **TC-03** | `--help` 및 커스텀 `--policy`/`--backend-service` 인자 해석 확인 |
| **FR-02** (AVX-512 VBMI 워크로드 및 정책 교차 진단) | **TC-02** | 모의 워크로드 3개 중 미완화 추정 2개 식별 확인 |
| **FR-03** (CEL 4대 실환경 함정 정적 감사) | **TC-02**, **TC-04** | `base64Decode` 우회, `.urlDecode()` 오탐, 64KB 미설정 검출 확인 |
| **FR-04** (가상 실행 스모크 테스트 모드) | **TC-02** | 1초 내 종료 코드 `0` 반환 및 `report.md` 생성 확인 |
| **FR-05** (순서 보장 배포 CLI 및 근본 조치 리포트) | **TC-04**, **TC-05** | `--preview` 선배포, `--no-preview` 전환, `JDK_JAVA_OPTIONS`, 4대 라벨 확인 |
| **NFR-01**~**NFR-04** (최소 IAM, 비대화형, 비식별화, 라벨) | **TC-02**, **TC-05**, **TC-06** | 비파괴 실행, 비대화형 파이프 호환, 가명화 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 6개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 노출 워크로드 진단 검증
- **검증 대상**: `FR-02`~`FR-04`, `NFR-03`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 1초 내 종료 코드 `0` 반환, `sample-project-id` 기준 노출 워크로드 및 CEL `FAIL`/`WARN` 리포트 생성

### TC-03: 커스텀 리전, WAF 정책 및 Backend Service 옵션 검증
- **검증 대상**: `FR-01`, `FR-02`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run -r asia-northeast3 --policy prod-java-waf-policy --backend-service java-api-backend`
- **기대 결과 (Pass 기준)**: 지정 리전, 정책, Backend Service 파라미터 정상 반영

### TC-04: 4대 CEL 함정 감사 표 및 복구 처방 포함 검증
- **검증 대상**: `FR-03`, `FR-05`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 검사
- **기대 결과 (Pass 기준)**: 4대 CEL 함정 감사 표, `request-body-inspection-size=64KB`, `--preview` 선배포 및 `UseAVX=2` 처방 포함

### TC-05: 4대 표준 라벨링 및 비식별화 감사 검증
- **검증 대상**: `FR-05`, `NFR-04`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 라벨 및 비식별화 검사
- **기대 결과 (Pass 기준)**: 4대 표준 라벨 포함, 실환경 프로젝트 ID 및 PII 0건 확인

### TC-06: 비대화형 파이프 입력 방어 및 읽기 전용 안전성 검증
- **검증 대상**: `NFR-01`, `NFR-02`
- **사전 조건**: 비대화형 표준 입력
- **실행 명령**: `echo "" | python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 입력 대기(Hang) 없이 종료 코드 `0` 반환 및 클라우드 정책 미변경 확인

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
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 실환경 프로젝트 ID 및 PII 0건, 4대 표준 라벨 포함 확인.
  3. 비대화형 환경(`not sys.stdin.isatty()`)에서 무정지 실행 보장.

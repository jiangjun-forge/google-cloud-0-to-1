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

# 테스트 설계서 (TDD): Vertex AI Search 데이터 저장소 색인 및 그라운딩 정합성 진단기 (vertex-search-grounding-validator)

본 문서는 `vertex-search-grounding-validator`의 기능 요구 사항(`FR-01`~`FR-06`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 계층형 환경 설정 및 데이터 저장소/버킷 자동 탐지(`FR-01`), 원본 대 색인 비율/파서/SA 권한/그라운딩 점수 진단(`FR-02`), 가상 실행 모드(`FR-03`), 델타 재색인 및 Layout Parser 처방 가이드(`FR-04`), `report.md` 절대 경로 저장(`FR-05`), 4대 표준 라벨링(`FR-06`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 7개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: 외부 API 호출 없이 모의 데이터 저장소 2종(`WARNING`/`OK`)의 색인율, 그라운딩 점수 및 델타 재색인 처방 생성을 확인한다.
  - **실환경 읽기 전용 감사 검증**: `roles/discoveryengine.viewer`, `roles/storage.objectViewer` 권한으로 데이터 저장소와 원본 버킷을 비파괴 점검한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

### 2.1 기능 요구 사항 검증 매핑 (`FR` → `TC`)

| 기능 요구 (`FR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **TC-01** | `diagnose.py` |
| **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | **TC-02** | `diagnose.py`, `report.md` |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-03** | `diagnose.py`, `report.md` |
| **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리 안내) | **TC-04** | `diagnose.py`, `report.md` |
| **FR-05** (마크다운 진단 리포트 자동 생성 및 덮어쓰기) | **TC-05** | `diagnose.py`, `report.md` |
| **FR-06** (사내 거버넌스 4대 필수 라벨링 적용) | **TC-06** | `diagnose.py`, `README.md` |

### 2.2 비기능 요구 사항 검증 매핑 (`NFR` → `TC`)

| 비기능 요구 (`NFR`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :---: | :--- |
| **NFR-01** (최소 IAM 권한 준수) | **TC-NFR-01** | `diagnose.py` |
| **NFR-02** (비대화형 환경 호환성) | **TC-NFR-02** | `diagnose.py` |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-NFR-03** | `diagnose.py`, `report.md` |
| **NFR-04** (리포트 절대 경로 저장 보장) | **TC-NFR-04** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: 계층형 환경 설정 및 데이터 저장소/버킷 자동 탐지 검증
- **검증 대상**: `FR-01`
- **사전 조건**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **실행 명령**: `python diagnose.py --help` 및 `python diagnose.py --dry-run -d enterprise-knowledge-ds -b my-docs-bucket -q "사내 보안 규정"`
- **기대 결과 (Pass 기준)**: 종료 코드 0을 반환하며 7개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `-b`/`--bucket`, `-d`/`--datastore`, `-l`/`--location`, `-q`/`--query`)가 출력되고, 지정한 데이터 저장소/버킷/프로브 질의가 우선 반영된다.

### TC-02: 원본 대 색인 비율, 파서, SA 권한 및 그라운딩 점수 진단 검증
- **검증 대상**: `FR-02`
- **사전 조건**: `roles/discoveryengine.viewer`, `roles/storage.objectViewer` 보유 환경(또는 모의 실행 환경).
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -l global -d <DS_ID> -b <BUCKET>` (모의: `python diagnose.py --dry-run`)
- **기대 결과 (Pass 기준)**: 원본 문서 수 대비 색인율, 문서 파서(`DIGITAL_PARSER` 대 `LAYOUT_PARSER`), SA 권한 및 그라운딩 점수를 평가하여 `OK`/`WARNING`/`FAIL`을 판정한다.

### TC-03: 가상 실행(`--dry-run`) 스모크 테스트 모드 검증
- **검증 대상**: `FR-03`
- **사전 조건**: GCP 인증 및 외부 API 호출이 없는 로컬 실행 환경.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 이내 종료 코드 0을 반환하며, 2개 모의 데이터 저장소(`77.1% WARNING`, `100.0% OK`) 진단 결과를 출력한다.

### TC-04: 델타 재색인, Layout Parser 전환 명령 및 콘솔 가이드 출력 검증
- **검증 대상**: `FR-04`
- **사전 조건**: Python 3.11+ 공용 가상 환경.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: Google Cloud 콘솔 URL(Bare URL), `gcloud discovery-engine documents import` 델타 재색인 명령 및 Layout Parser 전환 가이드가 출력된다.

### TC-05: 마크다운 리포트(`report.md`) 자동 생성 및 덮어쓰기 검증
- **검증 대상**: `FR-05`
- **사전 조건**: 쓰기 가능한 로컬 작업 디렉터리.
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 색인율, 파서 구성, 그라운딩 신뢰도 및 RAG 개선 처방을 담은 `report.md` 파일이 표준 서식으로 자동 생성 및 갱신된다.

### TC-06: 사내 거버넌스 4대 필수 라벨링 적용 검증
- **검증 대상**: `FR-06`
- **사전 조건**: `TC-05` 실행 후 생성된 `report.md` 및 `README.md` 존재.
- **실행 명령**: `report.md`, `README.md`, `diagnose.py` 내 RAG 연계 인프라 라벨링 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=vertex-search-grounding-validator`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

### TC-NFR-01: 최소 IAM 권한 준수 및 비파괴 감사 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: `discoveryengine.viewer`, `storage.objectViewer` 읽기 권한만 보유한 테스트 계정.
- **실행 명령**: `python diagnose.py -p <PROJECT_ID> -l global -d <DS_ID> -b <BUCKET>`
- **기대 결과 (Pass 기준)**: 데이터 저장소 색인이나 버킷을 변조하지 않고 읽기 전용 감사만으로 정상 완료된다.

### TC-NFR-02: 비대화형 CI/CD 환경 호환성 검증
- **검증 대상**: `NFR-02`
- **사전 조건**: 표준 입력이 리다이렉트된 비대화형 쉘 환경(`isatty() == False`).
- **실행 명령**: `python diagnose.py --dry-run < /dev/null`
- **기대 결과 (Pass 기준)**: 대화형 프롬프트 입력 대기(Hang) 없이 기본 후보를 자동 채택하고 종료 코드 0으로 종료된다.

### TC-NFR-03: 민감 정보 비식별화 및 Bare URL 보안 규약 검증
- **검증 대상**: `NFR-03`
- **사전 조건**: `--dry-run` 실행 후 생성된 `report.md` 존재.
- **실행 명령**: `report.md` 및 `diagnose.py` 정적 패턴 검사
- **기대 결과 (Pass 기준)**: 실제 사내 프로젝트 ID, 내부 문서 원문, PII 잔존 0건이며 가명 `sample-project-id`와 Bare URL `( https://... )` 표준만 사용된다.

### TC-NFR-04: 리포트 절대 경로 저장 보장 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: 스크립트 디렉터리 외부 작업 디렉터리(예: `/tmp`)에서 실행하는 환경.
- **실행 명령**: `cd /tmp && python <SAMPLE_DIR>/diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 실행 `cwd`(`/tmp`)와 무관하게 `<SAMPLE_DIR>/report.md` 절대 경로에 리포트가 정확히 저장된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 GCP API 호출 없이 모의 RAG 파이프라인 데이터로 가상 실행한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 대상 GCP 프로젝트 ID (미지정 시 `gcloud` 기본 프로젝트 사용). |
| `-b`, `--bucket` | `str` | `SOURCE_GCS_BUCKET` 또는 `''` | 원본 Cloud Storage 버킷 이름 (선택 사항). |
| `-d`, `--datastore` | `str` | `DATASTORE_ID` 또는 자동 탐지 | 점검 대상 Vertex AI Search 데이터 저장소 ID. |
| `-l`, `--location` | `str` | `LOCATION` 또는 `global` | 데이터 저장소 리전 위치 (기본값: `global`). |
| `-q`, `--query` | `str` | `TEST_QUERY` 또는 `'2026 클라우드 보안 정책 가이드라인'` | 그라운딩 검색 품질 검증용 프로브 질의어. |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 RAG 파이프라인 데이터로 색인 누락율 및 그라운딩 신뢰도 시뮬레이션
python diagnose.py --dry-run

# 2. 특정 데이터 저장소와 원본 Cloud Storage 버킷의 색인 정합성 및 프로브 질의 실측
python diagnose.py --project my-ai-project --location global --datastore enterprise-knowledge-ds --bucket my-docs-bucket --query "사내 보안 규정 개정 내역"

# 3. 대화형 마법사로 데이터 저장소 및 프로브 질의 설정 후 실행
python diagnose.py --config && python diagnose.py
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `gcloud` CLI 인증 상태 (`--dry-run` 시 불필요).
- **모의 데이터**: `--dry-run` 실행 시 2개 모의 데이터 저장소(`enterprise-knowledge-ds`, `customer-faq-ds`)와 가명 프로젝트 `sample-project-id`를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-06`, `TC-NFR-01`~`TC-NFR-04` 전 항목 100% 통과 및 종료 코드 0 반환.
  - 생성된 `report.md`에 실제 사내 프로젝트 ID 및 내부 문서 원문 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-02`, `TC-NFR-01` 읽기 전용 감사 정상 동작 확인.

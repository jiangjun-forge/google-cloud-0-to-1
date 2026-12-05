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

# 테스트 설계서 (TDD): Multi-Cluster GKE Inference Gateway 라우팅 진단기 (`gke-multi-cluster-inference-gateway`)

본 문서는 `gke-multi-cluster-inference-gateway`의 기능 요구 사항(`FR-01`~`FR-07`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: Global ALB 및 URL Map 라우팅 감사(`FR-01`), 백엔드 `LEAST_REQUEST` 및 KV-Cache 40% 오버플로/타임아웃 검사(`FR-02`), 서킷 브레이커/이상치 탐지 감사(`FR-03`), Hybrid/Internet NEG 검증(`FR-04`), 리포트 및 복구 처방 생성(`FR-05`), 공식 3대 제약 감사(`FR-06`), 4대 표준 라벨링(`FR-07`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 6개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: 17개 분산 클러스터 모의 데이터로 8대 항목(`CHK-01`~`CHK-08`) 판정과 `report.md` 및 `--json` 구조화 출력을 확인한다.
  - **실환경 읽기 전용 감사 검증**: `roles/compute.viewer` 권한으로 Global ALB URL Map, 백엔드 서비스, NEG 구성을 조회한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01** (Global ALB 및 URL Map 라우팅 규칙 감사) | **TC-02**, **TC-04** | `diagnose.py` |
| **FR-02** (백엔드 `LEAST_REQUEST`, KV-Cache, 타임아웃 감사) | **TC-02**, **TC-04** | `diagnose.py` |
| **FR-03** (서킷 브레이커 및 Outlier Detection 감사) | **TC-02**, **TC-04** | `diagnose.py` |
| **FR-04** (Hybrid/Internet NEG 무결성 검증) | **TC-02**, **TC-04** | `diagnose.py` |
| **FR-05** (완제품 `report.md` 및 복구 처방 생성) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-06** (공식 3대 제약 조건 감사 `CHK-06`~`CHK-08`) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-07** (4대 필수 표준 라벨링 적용) | **TC-05** | `diagnose.py`, `README.md` |
| **NFR-01** (최소 IAM 권한 준수) | **TC-04** | `diagnose.py` |
| **NFR-02** (가상 실행 모드 `--dry-run`) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **NFR-03** (크로스 플랫폼 단일 실행 및 보안 규약) | **TC-01**, **TC-02** | `diagnose.py` |
| **NFR-04** (리포트 절대 경로 저장 보장) | **TC-02** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 인터페이스 및 도움말 계약
- **실행 명령 및 사전 조건**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 6개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `--inference-path`, `--json`, `-m`/`--url-map`)가 누락 없이 출력된다.

### TC-02: 가상 실행 8대 항목 감사 및 절대 경로 저장
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 API 호출 없이 1초 이내 종료 코드 0 반환, `CHK-01`~`CHK-08` 판정 표와 As-Is/To-Be 비교표가 포함된 `report.md`를 스크립트 디렉터리 절대 경로에 생성한다.

### TC-03: JSON 출력 및 인퍼런스 경로 오버라이드
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run --inference-path /v1/responses --json`
- **기대 결과 (Pass 기준)**: 표준 출력으로 유효한 JSON 페이로드가 반환되며 커스텀 인퍼런스 경로가 반영된다.

### TC-04: 실환경 Global ALB/NEG 읽기 전용 감사
- **실행 명령 및 사전 조건**: `python diagnose.py -p <ID> -m <URL_MAP>` (사전 조건: `roles/compute.viewer`)
- **기대 결과 (Pass 기준)**: URL Map, 백엔드 서비스, Outlier Detection, NEG 구성을 읽기 전용으로 감사한다.

### TC-05: 4대 표준 라벨링 준수 검증
- **실행 명령 및 사전 조건**: `report.md` 및 가이드 명령 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=gke-multi-cluster-inference-gateway`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

실행 진입점: `python diagnose.py [OPTIONS]`

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (flag) | `False` | 실제 GCP 호출 없이 17개 분산 클러스터 모의 데이터로 완제품 리포트를 즉시 생성한다 |
| `--config` | `bool` (flag) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `""` (`PROJECT_ID`) | 진단 대상 GCP 프로젝트 ID (미지정 시 `gcloud` 활성 프로젝트 자동 감지) |
| `--inference-path` | `str` | `/v1/chat/completions` (`INFERENCE_PATH`) | 진단 대상 인퍼런스 엔드포인트 경로 |
| `--json` | `bool` (flag) | `False` | 진단 결과를 JSON 포맷으로 표준 출력한다 |
| `-m`, `--url-map` | `str` | `""` (`URL_MAP_NAME`) | 진단 대상 Global ALB URL Map 이름 (미지정 시 자동 탐지) |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 시뮬레이션 실행 (17개 분산 클러스터 모의 데이터 기반 8대 항목 감사)
python diagnose.py --dry-run

# 2. 특정 프로젝트와 Global ALB URL Map 지정 진단
python diagnose.py --project sample-project-id --url-map ai-inference-gw

# 3. 커스텀 인퍼런스 경로 지정 및 JSON 형식 출력 (CI/CD 연동)
python diagnose.py -p sample-project-id -m ai-inference-gw --inference-path /v1/responses --json

# 4. 대화형 환경 설정 저장 후 기본 실행
python diagnose.py --config && python diagnose.py
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `requirements.txt` 의존성 설치 상태.
- **모의 데이터**: `--dry-run` 실행 시 17개 분산 클러스터 모의 데이터와 가명 프로젝트 `sample-project-id`를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - `--json` 출력 파싱 오류 0건, `report.md` 내 실환경 프로젝트 ID 및 PII 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-04` 읽기 전용 감사 정상 동작 확인.

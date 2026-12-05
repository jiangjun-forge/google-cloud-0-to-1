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

# 테스트 설계서 (TDD): 사내 관문 SWG 헤더 주입 및 Context-Aware Access 단말기 인가 진단 (swg-tenant-access-guard)

본 문서는 `swg-tenant-access-guard`의 기능 요구 사항(`FR-01`~`FR-06`)과 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 요구 사항 추적성 매핑(`FR-* / NFR-* -> TC-*`), 테스트 케이스 상세 명세, 테스트용 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 설계와 환경 변수 규격은 [SDD](SDD.md)에서 다룬다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **검증 범위**: 계층형 환경 설정 및 조직/프록시 확정(`FR-01`), SWG 2대 헤더 및 CAA 단말기 정책/그룹 바인딩 진단(`FR-02`), 가상 실행 모드(`FR-03`), base64url 헤더 권장값 및 ACM 복구 명령(`FR-04`), `report.md` 절대 경로 저장(`FR-05`), 4대 표준 라벨링(`FR-06`) 및 비기능 규약(`NFR-01`~`NFR-04`).
- **테스트 레벨**:
  - **CLI 계약 검증**: `python diagnose.py --help`로 전체 8개 플래그와 기본값 노출을 확인한다.
  - **결정론적 가상 실행 검증 (`--dry-run`)**: SWG 프록시 및 GCP API 호출 없이 4대 통제 판정과 base64url 인코딩 헤더 권장값 및 `--json` 출력을 확인한다.
  - **실환경 읽기 전용 감사 검증**: `roles/accesscontextmanager.policyReader`, `roles/resourcemanager.organizationViewer` 권한으로 조직 CAA 정책과 SWG 헤더를 조회한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 대상 모듈 및 산출물 |
| :--- | :--- | :--- |
| **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **TC-01**, **TC-03** | `diagnose.py` |
| **FR-02** (SWG 헤더 및 CAA 단말기/그룹 바인딩 진단) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-03** (가상 실행 스모크 테스트 모드) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-04** (base64url 헤더 권장값 및 ACM 복구 명령) | **TC-02**, **TC-04** | `diagnose.py`, `report.md` |
| **FR-05** (마크다운 리포트 `report.md` 자동 생성) | **TC-02**, **TC-03** | `diagnose.py`, `report.md` |
| **FR-06** (4대 필수 표준 라벨링 적용) | **TC-05** | `diagnose.py`, `README.md` |
| **NFR-01** (최소 IAM 권한 준수) | **TC-04** | `diagnose.py` |
| **NFR-02** (비대화형 환경 호환성) | **TC-02**, **TC-03** | `diagnose.py` |
| **NFR-03** (민감 정보 비식별화 및 보안 규약) | **TC-02** | `diagnose.py`, `report.md` |
| **NFR-04** (리포트 절대 경로 저장 보장) | **TC-02** | `diagnose.py`, `report.md` |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 인터페이스 및 도움말 계약
- **실행 명령 및 사전 조건**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 0 반환, 8개 CLI 플래그(`--dry-run`, `--config`, `-p`/`--project`, `--domain`, `--group-email`, `--json`, `--org-id`, `--proxy-url`)가 누락 없이 출력된다.

### TC-02: 가상 실행 4대 통제 진단 및 절대 경로 저장
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 외부 호출 없이 1초 이내 종료 코드 0 반환, `example-corp.com` 기준 4대 통제 판정과 `X-Goog-Allowed-Resources` base64url 권장값이 포함된 `report.md`를 생성한다.

### TC-03: 조직 ID/도메인 오버라이드 및 JSON 출력
- **실행 명령 및 사전 조건**: `python diagnose.py --dry-run --org-id 123456789012 --domain example-corp.com --json`
- **기대 결과 (Pass 기준)**: 표준 출력으로 유효한 JSON 페이로드가 반환되며 지정된 조직 ID와 도메인이 반영된다.

### TC-04: 실환경 SWG/ACM 읽기 전용 감사
- **실행 명령 및 사전 조건**: `python diagnose.py --org-id <ORG_ID> --domain <DOMAIN>` (사전 조건: `policyReader`, `organizationViewer`)
- **기대 결과 (Pass 기준)**: 정책을 변조하지 않고 읽기 전용으로 SWG 헤더와 Access Level 구성을 진단한다.

### TC-05: 4대 표준 라벨링 준수 검증
- **실행 명령 및 사전 조건**: `report.md` 및 가이드 검토
- **기대 결과 (Pass 기준)**: `managed-by=google-cloud-0-to-1`, `scenario=swg-tenant-access-guard`, `env=sample`, `created-by=customer-engineer` 4대 라벨이 온전히 포함된다.

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

메인 `README.md`에는 3단계 기본 실행(`--dry-run`, `--config`, 인자 없는 실행)만 노출하며, 테스트 및 고급 제어용 세부 CLI 플래그는 본 절에서 일괄 관리한다.

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 모의 데이터를 활용하여 실제 호출 없이 진단 로직을 사전 검증한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | Google Cloud 프로젝트 ID (미지정 시 `gcloud` 활성 프로젝트 자동 감지). |
| `--domain` | `str` | `ALLOWED_DOMAIN` 또는 `example-corp.com` | 사내 승인 허용 Google Workspace 도메인. |
| `--group-email` | `str` | `AUTHORIZED_GROUP_EMAIL` 또는 `gcp-authorized-users@example-corp.com` | Context-Aware Access 인가 관리자 보안 그룹 이메일. |
| `--json` | `bool` (`store_true`) | `False` | 진단 결과를 JSON 형식으로 표준 출력한다. |
| `--org-id` | `str` | `TARGET_ORG_ID` 또는 활성 조직 | Google Cloud 조직 ID (미지정 시 `gcloud` 활성 조직 자동 감지). |
| `--proxy-url` | `str` | `SWG_PROXY_URL` 또는 `https://swg-proxy.internal.example-corp.com:8080` | 사내 관문 SWG 프록시 엔드포인트 URL. |

### 테스트 및 실전 호출 조합 예시

```bash
# 1. 가상 모의 데이터로 SWG 헤더 및 Context-Aware Access 4대 통제 시뮬레이션
python diagnose.py --dry-run

# 2. 특정 조직 및 사내 도메인, 관문 프록시 URL 지정 실측 진단
python diagnose.py --org-id 123456789012 --domain example-corp.com --group-email gcp-admins@example-corp.com --proxy-url https://swg.internal.example-corp.com:8080

# 3. CI/CD 보안 감사 파이프라인용 JSON 결과 추출
python diagnose.py --org-id 123456789012 --domain example-corp.com --json
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **테스트 환경**: Python 3.11+ 공용 가상 환경, `gcloud` CLI 인증 상태 (`--dry-run` 시 불필요).
- **모의 데이터**: `--dry-run` 실행 시 가명 조직 `123456789012`, 도메인 `example-corp.com` 모의 데이터를 사용하여 외부 호출 없이 검증한다.
- **합격 기준 (Exit Criteria)**:
  - `TC-01`~`TC-03`, `TC-05` 전 항목 100% 통과 및 종료 코드 0 반환.
  - `--json` 출력 파싱 오류 0건, `report.md` 내 실제 조직 ID 및 사내 도메인 잔존 0건.
  - 실환경 검증 환경 가용 시 `TC-04` 읽기 전용 감사 정상 동작 확인.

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

# 기술 상세 설계서 (TDD): 국가 핵심 기술(NCT) 생성형 AI 보안 통제 및 데이터 주권 진단기 (korea-nct-compliance-checker)

본 문서는 `korea-nct-compliance-checker` 도구의 요구 사항 추적성 매핑, CLI 호출 옵션 상세 명세, 환경 변수 계층형 폴백 규격, 7대 기술 통제 기능 구현 명세(FR) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 런타임 토폴로지 및 비기능 거버넌스 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (물리적 국내 위치) | **NFR-01** (비파괴성 및 안전성) | **FR-01** (`gcp.resourceLocations` 서울 리전 강제) | `diagnose.py` (`check_resource_locations`) |
| **BR-02** (사외 유출 차단) | **NFR-01** (비파괴성 및 안전성) | **FR-02** (RAG 벡터 인덱스 생성 IAM Deny) | `diagnose.py` (`check_iam_deny_policies`) |
| **BR-03** (이중 암호화 의무) | **NFR-03** (실행 성능) | **FR-03** (Cloud KMS CMEK 이중 암호화 감사) | `diagnose.py` (`check_cmek_keys`) |
| **BR-04** (국내 격리 추론) | **NFR-03** (실행 성능) | **FR-04** (Vertex AI 서울 리전 엔드포인트 격리) | `diagnose.py` (`check_vertex_endpoint`) |
| **BR-05** (감사 추적) | **NFR-01** (비파괴 스캔) | **FR-05** (Cloud Audit Logs 데이터 접근 감사 로깅) | `diagnose.py` (`check_audit_logs`) |
| **BR-06** (외국 기업 배제) | **NFR-04** (민감 정보 비식별화) | **FR-06** (사외 도메인 차단 조직 정책 감사) | `diagnose.py` (`check_allowed_domains`) |
| **BR-07** (제공자 임의 접근 차단) | **NFR-01** (안전성 보장) | **FR-07** (Access Approval 및 Transparency 감사) | `diagnose.py` (`check_access_approval`) |
| **BR-08** (사내 거버넌스 4대 필수 라벨링) | **NFR-04**, **NFR-05** (거버넌스 및 절대 경로 저장) | **FR-08** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py`, `report.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 GCP API 호출 없이 모의 감사 데이터로 7대 통제를 가상 실행한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 진단 대상 GCP 프로젝트 ID (미지정 시 `gcloud` 기본 프로젝트 사용). |
| `-r`, `--region` | `str` | `TARGET_REGION` 또는 `asia-northeast3` | 데이터 보관 및 처리 대상 국내 리전 (기본값: `asia-northeast3`). |

### 실전 호출 예시

```bash
# 1. 가상 모의 감사 데이터로 7대 핵심 기술 통제 시뮬레이션
python diagnose.py --dry-run

# 2. 특정 프로젝트의 서울 리전 기준 NCT 컴플라이언스 실측 감사
python diagnose.py --project my-nct-project --region asia-northeast3

# 3. 대화형 마법사로 프로젝트 및 리전 설정 저장 후 기본 실행
python diagnose.py --config && python diagnose.py
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `TARGET_REGION` | 물리적 국내 보관 및 추론 점검 리전 | `asia-northeast3` |
| `ORGANIZATION_ID` | 상위 조직 정책 참조용 Google Cloud 조직 ID | 미지정 시 프로젝트 상속 유효 정책(Effective Policy) 조회 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값 (asia-northeast3)`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 점검 영역 | 실행 명령어 | 판정 알고리즘 (Evaluation Logic) |
| :--- | :--- | :--- | :--- |
| **FR-01** | 물리적 국내 위치 | `gcloud resource-manager org-policies describe constraints/gcp.resourceLocations --project=<PROJECT> --format=json` | 정책 규칙의 `spec.rules`에 서울 리전(`asia-northeast3`) 허용 제약이 존재하면 `PASS`, 다른 리전 허용 또는 미설정 시 `FAIL`. |
| **FR-02** | RAG 벡터 유출 차단 | `gcloud iam deny-policies list --attachment-point=cloudresourcemanager.googleapis.com/projects/<PROJECT> --format=json` | 프로젝트에 적용된 IAM Deny 정책 목록이 1개 이상 존재하고 활성화되어 있으면 `PASS`, 미설정 시 `FAIL`. |
| **FR-03** | KMS CMEK 이중 암호화 | `gcloud kms keyrings list --location=<REGION> --project=<PROJECT> --format=json` | 대상 서울 리전에 활성화된 Cloud KMS 키링 및 암호화 키가 1개 이상 식별되면 `PASS`, 구글 기본 키 사용 시 `FAIL`. |
| **FR-04** | 추론 리전 국소화 | `gcloud config get-value api_endpoint_overrides/aiplatform` | API 엔드포인트 오버라이드 값이 서울 리전(`asia-northeast3-aiplatform.googleapis.com`)을 가리키면 `PASS`, 기본 글로벌 엔드포인트 참조 가능성 존재 시 `WARN`. |
| **FR-05** | 데이터 접근 감사 로그 | `gcloud logging sinks list --project=<PROJECT> --format=json` | 구성된 Cloud Logging 싱크가 1개 이상 존재하여 감사 로그 외부 안전 격리 보관이 설정되어 있으면 `PASS`, 없으면 `FAIL`. |
| **FR-06** | 사외 및 외국 계정 배제 | `gcloud resource-manager org-policies describe constraints/iam.allowedPolicyMemberDomains --project=<PROJECT> --format=json` | 정책 규칙의 `spec.rules`에 사내 승인된 Google Workspace 고객 ID 목록 제약이 설정되어 있으면 `PASS`, 미설정 시 `FAIL`. |
| **FR-07** | CSP 임의 접근 차단 | `gcloud access-approval settings get --project=<PROJECT> --format=json` | `enrolledServices`에 서비스가 등록되어 Google 엔지니어 접근 시 사전 고객 승인을 강제하면 `PASS`, 미등록 또는 비활성화 시 `WARN`. |
| **FR-08** | 사내 거버넌스 4대 필수 라벨링 | 리소스 생성 및 점검 시 4대 표준 라벨 주입 검증 | 국가 핵심 기술 통제 리소스 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=korea-nct-compliance-checker`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다. |

### 핵심 컴포넌트 구성
- `parse_args`: CLI 인자 파싱 및 환경 변수 폴백 처리.
- `detect_project_id`: CLI, `.env`, `gcloud config` 순으로 프로젝트 ID 확정.
- `run_gcloud_json`: `subprocess.run(..., capture_output=True, text=True, check=True)` 기반 JSON 역직렬화 및 Fail-Safe 예외 격리.
- `inspect_live_environment`: 7대 통제 영역 순차 감사 및 `PASS`/`WARN`/`FAIL` 판정.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 스크립트 디렉터리 절대 경로에 7대 핵심 기술 통제 매트릭스, 준수율 요약 및 미달 항목별 `gcloud` 복구 명령어를 담은 Markdown 리포트를 덮어쓰기 저장한다.
- **CLI 도움말 검증**: `python diagnose.py --help` 실행 시 4개 CLI 옵션과 설명이 오류 없이 출력되어야 한다.
- **가상 실행 스모크 검증**: `python diagnose.py --dry-run` 실행 시 종료 코드 `0`으로 완료되고 `report.md`가 생성되어야 한다.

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

# 기술 상세 설계서 (TDD): 혁신 금융 서비스 규제 준수 보안 경계 진단 가이드 (korea-regulatory-perimeter-guard)

본 문서는 `korea-regulatory-perimeter-guard` 도구의 요구 사항 추적성 매핑, CLI 호출 옵션 상세 명세, 환경 변수 계층형 폴백 규격, 9대 금융 규제 기술 통제 구현 명세(FR) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 런타임 토폴로지 및 비기능 거버넌스 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (논리적 망 분리) | **NFR-01** (비파괴성 및 안전성) | **FR-01** (VPC-SC 보안 경계 내 Vertex AI 보호) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-02** (외부망 격리) | **NFR-01** (비파괴성 및 안전성) | **FR-02** (VPC-SC 내부 실시간 웹 검색 격리) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-03** (전자기록 보존) | **NFR-03** (실행 성능) | **FR-03** (Cloud Storage 5년 Bucket Lock 및 보존) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-04** (데이터 암호화) | **NFR-03** (실행 성능) | **FR-04** (고객 관리 암호화 키 CMEK 전면 적용) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-05** (감사 추적) | **NFR-01** (비파괴 스캔) | **FR-05** (데이터 접근 감사 로그 `DATA_READ`/`DATA_WRITE`) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-06** (AI 모델 안전성) | **NFR-02** (고가용성 및 복원력) | **FR-06** (Model Armor 실시간 프롬프트 인젝션 방어) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-07** (개인 신용 정보 보호) | **NFR-04** (민감 정보 비식별화) | **FR-07** (SDP 개인 신용 정보 가명 처리 템플릿) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-08** (자격 증명 유출 차단) | **NFR-01** (안전성 보장) | **FR-08** (서비스 계정 키 발급 차단 및 WIF 강제) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-09** (전송 구간 암호화) | **NFR-02** (보안 통제) | **FR-09** (전송 구간 고강도 암호화 TLS 1.2+ 강제) | `diagnose.py` (`diagnose_live`, `get_mock_findings`) |
| **BR-10** (사내 거버넌스 4대 필수 라벨링) | **NFR-04**, **NFR-05** (거버넌스 및 절대 경로 저장) | **FR-10** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py`, `report.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 GCP API 호출 없이 모의 가상 데이터로 9대 금융 규제를 스모크 테스트한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 진단 대상 Google Cloud 프로젝트 ID. |
| `--audit-bucket` | `str` | `AUDIT_BUCKET_NAME` 또는 자동 탐지 | FSI 감사 로그 및 AI 입출력 저장용 Cloud Storage 버킷 이름. |
| `--fail-on-violation` | `bool` (`store_true`) | `False` | 규제 미달(`FAIL`) 항목 발견 시 종료 코드 `1`을 반환한다 (CI/CD 게이트용). |
| `--kms-key` | `str` | `KMS_KEY_NAME` 또는 자동 탐지 | 검증 대상 고객 관리 암호화 키(CMEK) 리소스 경로. |
| `-l`, `--location` | `str` | `LOCATION` 또는 `asia-northeast3` | 검사 대상 인프라 리전 (기본값: `asia-northeast3`). |

### 실전 호출 예시

```bash
# 1. 가상 모의 데이터로 9대 금융 규제 보안 경계 진단 시뮬레이션
python diagnose.py --dry-run

# 2. 특정 금융 프로젝트의 감사 버킷과 CMEK 키를 지정하여 실측 감사
python diagnose.py --project my-fsi-project --location asia-northeast3 --audit-bucket my-fsi-audit-logs --kms-key projects/my-fsi-project/locations/asia-northeast3/keyRings/fsi-ring/cryptoKeys/cmek-key

# 3. CI/CD 배포 파이프라인에서 규제 미달(FAIL) 발견 시 빌드 차단
python diagnose.py -p my-fsi-project --fail-on-violation
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `LOCATION` | 금융 보안 경계 및 암호화 키 점검 리전 | `asia-northeast3` |
| `AUDIT_BUCKET_NAME` | 5년 불변 보존(Bucket Lock) 점검 대상 버킷 이름 | 미지정 시 프로젝트 내 버킷 자동 탐지 또는 대화형 선택 |
| `KMS_KEY_NAME` | CMEK 바인딩 검증용 Cloud KMS 키 리소스 경로 | 미지정 시 대상 리전 키링 내 활성 키 자동 탐지 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값 (asia-northeast3)`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 점검 명칭 | 실행 명령어 | 판정 알고리즘 (Evaluation Logic) |
| :--- | :--- | :--- | :--- |
| **FR-01** | VPC-SC 보안 경계 | `gcloud access-context-manager perimeters list --format=json` | 프로젝트가 포함된 서비스 경계의 `restrictedServices`에 `aiplatform.googleapis.com`이 포함되어 있으면 `PASS`, 아니면 `FAIL`. |
| **FR-02** | 웹 검색 Grounding 격리 | 아키텍처 정적 분석 | VPC-SC 내부에서 외부 검색 도구 호출 시 Egress 차단 위험을 경고하고 DMZ 프로젝트 분리 구조를 `WARN`으로 권고. |
| **FR-03** | Cloud Storage 5년 보존 | `gcloud storage buckets describe gs://<BUCKET> --format=json` | `retention_policy.retention_period >= 157680000` (5년) 및 `is_locked == true`이면 `PASS`, 잠금 미설정 시 `WARN`, 미달 시 `FAIL`. |
| **FR-04** | 고객 관리 암호화 키 | `gcloud storage buckets describe gs://<BUCKET> --format=json` | `encryption.default_kms_key_name`이 활성 Cloud KMS 키와 일치하면 `PASS`, Google 기본 키면 `FAIL`. |
| **FR-05** | 데이터 접근 감사 로그 | `gcloud projects get-iam-policy <PROJECT> --format=json` | `auditConfigs` 내 `allServices` 또는 `aiplatform.googleapis.com`에 `DATA_READ`와 `DATA_WRITE`가 모두 포함되면 `PASS`, 아니면 `FAIL`. |
| **FR-06** | Model Armor 가드레일 | `gcloud beta model-armor templates list --location=<LOC> --format=json` | 대상 리전에 활성화된 Model Armor 템플릿이 1개 이상 존재하면 `PASS`, 없으면 `FAIL`. |
| **FR-07** | SDP 가명 처리 템플릿 | `gcloud dlp inspect-templates list --location=<LOC> --format=json` | 대상 리전에 Sensitive Data Protection 검사 템플릿이 존재하면 `PASS`, 없으면 `WARN`. |
| **FR-08** | 서비스 계정 키 발급 차단 | `gcloud resource-manager org-policies describe constraints/iam.disableServiceAccountKeyCreation --project=<PROJECT> --format=json` | 정책 규칙의 `spec.rules`에 `enforce: true`가 설정되어 있으면 `PASS`, 아니면 `FAIL`. |
| **FR-09** | 전송 구간 TLS 1.2+ 암호화 | `gcloud compute ssl-policies list --project=<PROJECT> --format=json` | `minTlsVersion`이 `TLS_1_2` 또는 `TLS_1_3`인 커스텀 SSL 정책이 식별되면 `PASS`, 없으면 `WARN`. |
| **FR-10** | 사내 거버넌스 4대 필수 라벨링 | 리소스 생성 및 점검 시 4대 표준 라벨 주입 검증 | 혁신 금융 서비스 통제 리소스 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=korea-regulatory-perimeter-guard`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다. |

### 핵심 컴포넌트 구성
- `parse_args`: 7개 CLI 인자 및 환경 변수 계층형 파싱.
- `run_gcloud_json`: `subprocess.run(..., capture_output=True, text=True, check=True)` 기반 Fail-Safe JSON 파서.
- `print_report`: 9대 항목 `[PASS]`/`[WARN]`/`[FAIL]` 분류, `report.md` 덮어쓰기 저장 및 `--fail-on-violation` 종료 코드 제어.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 스크립트 디렉터리 절대 경로에 9대 금융 규제 항목별 판정 결과, 법적 근거 및 `gcloud` 복구 명령어를 포함한 Markdown 리포트를 덮어쓰기 저장한다.
- **CLI 도움말 검증**: `python diagnose.py --help` 실행 시 7개 CLI 옵션과 설명이 오류 없이 출력되어야 한다.
- **가상 실행 스모크 검증**: `python diagnose.py --dry-run` 실행 시 정상 완료되고 `report.md`가 생성되어야 한다.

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

# 혁신 금융 서비스 규제 준수 보안 경계 진단 가이드 (korea-regulatory-perimeter-guard)

대한민국 금융위원회의 「금융 분야 망 분리 개선 로드맵」(생성형 AI 활용 특례), 통합 「금융분야 AI 가이드라인」, 금융감독원 「금융 AI 위험관리 프레임워크(AI RMF)」, 금융보안원 「금융분야 인공지능 보안 안내서」 및 전자금융감독규정에 따라, 퍼블릭 클라우드 인프라가 책임져야 하는 9대 핵심 기술적 통제(Technical Controls)를 종합 점검하고 금융감독원 및 금융보안원(FSI) 보안성 심의 결격 사유를 사전 예방하는 진단 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 금융위원회 「금융 분야 망 분리 개선 로드맵」(생성형 AI 특례) 및 전자금융감독규정에 따른 9대 인프라 기술적 보안 통제 상태를 전수 점검해야 할 때
- [ ] 혁신 금융 서비스 지정 및 금융보안원 보안성 심의 전 VPC Service Controls 경계, 서울 리전 CMEK 암호화, TLS 1.2+ 정책 적용 여부를 검증해야 할 때
- [ ] 감사 기록 5년 불변 보존(Cloud Storage Bucket Lock), 서비스 계정 키 발급 차단(`iam.disableServiceAccountKeyCreation`), 개인 신용 정보 가명화(SDP 템플릿) 누락을 사전 차단하고자 할 때

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

```text
진단 요약: 총 9개 규제 항목 중 충족 4건, 주의 2건, 미달 3건
----------------------------------------------------------------------------------------
ID      | 분류             | 상태     | 진단 항목 및 조치 요약
----------------------------------------------------------------------------------------
FR-01   | 논리적 망 분리        | [PASS] | VPC-SC 보안 경계 내 Vertex AI 보호 확인
FR-03   | 데이터 보호         | [FAIL] | Cloud Storage 5년 불변 보존(Bucket Lock) 미설정 (법 제22조)
FR-04   | 데이터 보호         | [PASS] | 고객 관리 암호화 키(CMEK) 전면 바인딩 확인 (감독규정 제14조)
FR-05   | 감사 추적          | [FAIL] | Vertex AI 데이터 접근 감사 로그(DATA_READ/WRITE) 미설정
FR-08   | 접근 통제          | [FAIL] | 서비스 계정 키 생성 차단 조직 정책 미적용 (감독규정 제13조)
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

상세 CLI 옵션(`--project`, `--location`, `--audit-bucket`, `--kms-key`, `--fail-on-violation`) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 최소 IAM 권한

| 역할 (Role) | 필요 사유 |
| :--- | :--- |
| `Access Context Manager 독자(roles/accesscontextmanager.reader)` | VPC-SC 서비스 보안 경계 설정 조회 |
| `Compute 뷰어(roles/compute.viewer)` | SSL 정책 TLS 최소 버전 조회 |
| `DLP 검사 템플릿 독자(roles/dlp.inspectTemplatesReader)` | Sensitive Data Protection 가명 처리 템플릿 조회 |
| `Cloud Logging 뷰어(roles/logging.viewer)` | 프로젝트 IAM 감사 로그(`auditConfigs`) 설정 조회 |
| `조직 정책 뷰어(roles/orgpolicy.policyViewer)` | 서비스 계정 키 생성 차단 조직 정책 조회 |
| `스토리지 관리자(roles/storage.admin)` | Cloud Storage 버킷 5년 보존 정책 및 잠금 상태 조회 |

### 핵심 조치 및 참조 링크
- VPC Service Controls 콘솔 ( https://console.cloud.google.com/security/service-perimeter )
- Cloud Storage 버킷 콘솔 ( https://console.cloud.google.com/storage/browser )
- Cloud KMS 콘솔 ( https://console.cloud.google.com/security/kms )
- `constraints/iam.disableServiceAccountKeyCreation` 강제, `RESTRICTED` TLS 1.2+ SSL 정책 생성 및 감사 버킷 5년(`157680000s`) Bucket Lock 적용으로 미달 항목을 보완한다.
- 통제 대상 GCP 리소스 생성 시 4대 표준 라벨을 필수로 적용한다:
  `--labels=managed-by=google-cloud-0-to-1,scenario=korea-regulatory-perimeter-guard,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~) 명세
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, 보안 경계 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 상세 옵션, 환경 변수 폴백 및 9대 규제 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 진단 및 상태 점검만 수행하므로 자체적으로 영구 리소스를 생성하지 않는다. 테스트용으로 생성한 잠금되지 않은 버킷은 아래 명령어로 정리한다:

```bash
gcloud storage rm -r gs://<TEST_BUCKET_NAME>
```

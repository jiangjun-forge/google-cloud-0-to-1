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

# 국가 핵심 기술(NCT) 생성형 AI 보안 통제 및 데이터 주권 진단기 (korea-nct-compliance-checker)

대한민국 산업기술의 유출방지 및 보호에 관한 법률(산업기술보호법) 및 산업통상자원부 「국가 핵심 기술 클라우드 컴퓨팅 서비스 이용을 위한 보안 관리 안내서」에 따라, 국가 핵심 기술(NCT) 취급 기업이 생성형 AI 워크로드를 도입할 때 요구되는 7대 핵심 기술적 통제(Technical Controls)를 종합 점검하고 불법 기술 수출 및 데이터 유출 리스크를 사전 예방하는 진단 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 산업기술보호법 및 산자부 「국가 핵심 기술 클라우드 보안 관리 안내서」의 7대 기술적 보안 통제 준수 여부를 실사 전에 일괄 점검해야 할 때
- [ ] R&D 도면 등 핵심 데이터가 보관된 프로젝트의 해외 리전 생성 차단(`gcp.resourceLocations`), RAG 벡터 유출 차단(IAM Deny), 서울 리전 CMEK 이중 암호화 적용 여부를 검증해야 할 때
- [ ] 사외 및 외국 기업 계정 공유 차단(`iam.allowedPolicyMemberDomains`), 데이터 접근 감사 로그, 클라우드 사업자 임의 접근 사전 승인(Access Approval) 증적이 필요할 때

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

```text
=====================================================================================
국가 핵심 기술(NCT) 대상 생성형 AI 보안 통제 및 데이터 주권 진단 도구
진단 모드: 가상 실행 (Dry-run)
대상 프로젝트: sample-project-id
지정 리전: asia-northeast3 (대한민국 서울 리전)
=====================================================================================
[*] 가상 모의 감사 데이터를 로드하고 점검 항목을 시뮬레이션한다...
[항목별 기술적 보안 통제 준수 현황]
-------------------------------------------------------------------------------------
구분                 보안 통제 항목                         상태       현재 상태
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

상세 CLI 옵션(`--project`, `--region`) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 최소 IAM 권한

| 역할 (Role) | 최소 IAM 권한 |
| :--- | :--- |
| `Access Approval 뷰어(roles/accessapproval.viewer)` | `accessapproval.settings.get` |
| `보안 검토자(roles/iam.securityReviewer)` | `iam.denyPolicies.get`, `iam.denyPolicies.list` |
| `Cloud KMS 뷰어(roles/cloudkms.viewer)` | `cloudkms.keyRings.list`, `cloudkms.cryptoKeys.list` |
| `Cloud Logging 뷰어(roles/logging.viewer)` | `logging.views.access` |
| `조직 정책 뷰어(roles/orgpolicy.policyViewer)` | `orgpolicy.policies.list`, `orgpolicy.constraints.list` |

### 핵심 조치 및 참조 링크
- 리소스 위치 조직 정책 가이드 ( https://cloud.google.com/resource-manager/docs/organization-policy/defining-locations )
- 대한민국 Data Boundary 패키지 ( https://cloud.google.com/assured-workloads/docs/control-packages/south-korea-data-boundary )
- Cloud KMS 콘솔 ( https://console.cloud.google.com/security/kms )
- `gcloud access-approval settings update --project=$PROJECT_ID --enrolled-services=all-services`로 사업자 접근 사전 승인을 활성화하고, 사외 도메인 차단(`iam.allowedPolicyMemberDomains`)을 적용한다.
- 통제 대상 GCP 리소스 생성 시 4대 표준 라벨을 필수로 적용한다:
  `--labels=managed-by=google-cloud-0-to-1,scenario=korea-nct-compliance-checker,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~) 명세
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, 보안 경계 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 상세 옵션, 환경 변수 폴백 및 7대 통제 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 진단 도구는 환경 설정을 조회하는 읽기 전용 스크립트이므로 별도의 클라우드 리소스를 생성하지 않는다. 테스트용으로 생성한 Cloud KMS 키링이나 IAM Deny 정책은 아래 명령어로 정리한다:

```bash
gcloud iam deny-policies delete nct-rag-deny --attachment-point=cloudresourcemanager.googleapis.com/projects/PROJECT_ID
gcloud kms keys versions destroy 1 --key=nct-cmek-key --keyring=nct-keyring --location=asia-northeast3
```

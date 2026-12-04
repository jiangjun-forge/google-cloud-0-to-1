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

# 사내 관문 SWG 헤더 주입 및 Context-Aware Access 단말기 인가 진단 (swg-tenant-access-guard)

금융권 및 엔터프라이즈 환경에서 사내 관문 프록시(SWG)의 테넌트 제한 HTTP 헤더 주입 상태와 Context-Aware Access(CAA) 인가 단말기 접근 통제 정책을 종합 진단하여, 금융보안원 생성형 AI 보안대책 이행서 준수 및 외부 비인가 조직으로의 데이터 유출을 방어하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 사내 단말기에서 개인 Gmail(`@gmail.com`) 또는 비인가 Google 계정으로 로그인해 사내 데이터를 프롬프트로 유출할 위험을 차단해야 할 때
- [ ] 사내 승인 계정으로 외부 타사 GCP 조직이나 개인 프로젝트에 우회 접속하는 테넌트 반출 경로(`X-Goog-Allowed-Resources`)를 점검해야 할 때
- [ ] 금융보안원 생성형 AI 보안대책 이행서 3.2 항목에 따라 Context-Aware Access 기반 회사 지급 인가 단말기 접속 통제를 검증해야 할 때

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

```text
종합 진단 상태         : ACTION_REQUIRED
----------------------------------------------------------------------------
1. [PASS] SWG_HEADER_DOMAIN_RESTRICTION
   대상 헤더: X-GoogApps-Allowed-Domains (example-corp.com)
2. [WARNING] SWG_HEADER_TENANT_RESTRICTION
   대상 헤더: X-Goog-Allowed-Resources (누락 - 외부 GCP 조직 우회 위험)
   필요 권장값: eyJyZXNvdXJjZXMiOlsib3JnYW5pemF0aW9ucy8xMjM0NTY3ODkwMTIiXSwib3B0aW9ucyI6InN0cmljdCJ9
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

상세 CLI 옵션(`--org-id`, `--domain`, `--group-email`, `--proxy-url`, `--project`, `--json`) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 최소 IAM 권한

| 역할 (Role) | 설명 |
| :--- | :--- |
| `액세스 컨텍스트 관리자 정책 독자(roles/accesscontextmanager.policyReader)` | Context-Aware Access 레벨 및 정책 조회 |
| `조직 뷰어(roles/resourcemanager.organizationViewer)` | 조직 리소스 및 계층 구조 확인 |

### 핵심 조치 및 참조 링크
- Access Context Manager 콘솔 ( https://console.cloud.google.com/security/access-levels )
- Organization Restrictions 헤더 규격 ( https://docs.cloud.google.com/resource-manager/docs/organization-restrictions/overview )
- Google Workspace 개인 계정 로그인 차단 설정 ( https://support.google.com/a/answer/1668854 )
- Context-Aware Access 개요 ( https://docs.cloud.google.com/chrome-enterprise-premium/docs/overview )
- SWG 프록시에서 `X-GoogApps-Allowed-Domains` 및 `X-Goog-Allowed-Resources` 헤더를 주입하고(상세 규격은 [SDD](docs/SDD.md) 참조), 연계 리소스 생성 시 4대 표준 라벨을 필수로 적용한다:
  `--labels=managed-by=google-cloud-0-to-1,scenario=swg-tenant-access-guard,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~) 명세
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, SWG/CAA 보안 경계 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 상세 옵션, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

테스트 목적으로 생성한 Access Context Manager 임시 액세스 레벨을 삭제하려면 아래 명령을 수행하고 프록시 테스트 헤더 룰을 비활성화한다:

```bash
gcloud access-context-manager levels delete CorpDeviceOnly --policy=<POLICY_ID> --quiet
```

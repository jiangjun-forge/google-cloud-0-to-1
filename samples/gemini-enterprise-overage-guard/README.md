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

# Gemini Enterprise 추가 과금 방어 및 비인가 API 호출 차단 가드 (gemini-enterprise-overage-guard)

Gemini Enterprise 전사 도입 환경에서 라이선스 일일 풀링 쿼터 초과 쓰로틀링 위험뿐만 아니라, 임직원이 Google AI Studio에서 회사 Cloud Billing 결제 계정으로 API 키를 발급하거나 유료 API를 호출하는 섀도우 과금 누수를 차단하고 계열사 중간 관리자 결제 권한 거버넌스(Billing RBAC)를 진단 및 처방하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] 오버리지 빌링이 비활성화(OFF)된 상태에서 피크 시간대 일일 풀링 쿼터가 소진되어 전사 AI 질의가 일시 차단되는 경우
- [ ] 오버리지 토글이 활성화(ON)되었으나 월 지출 상한선(Spend Cap)이 없어 초과 비용(Runaway Cost) 청구 위험이 있는 경우
- [ ] 임직원이 Google AI Studio에서 회사 결제 계정이 연결된 프로젝트로 API 키(`AIzaSy...`)를 발급해 `generativelanguage.googleapis.com` 종량제 과금을 유발하는 경우
- [ ] 계열사 중간 관리자에게 `roles/billing.admin` 또는 `roles/billing.user` 권한이 부여되어 미승인 유료 프로젝트가 생성되는 경우

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
권장 월간 지출 상한(Cap): $1,000.00 | 예산 알림 임계치: 80%
----------------------------------------------------------------------------------------
[1. 엔터프라이즈 에디션별 오버리지 및 일일 쿼터 현황]
* Gemini Enterprise Plus
  - 오버리지 빌링 설정: ON (활성화) | 일일 쿼터 소진율: 78.5%
  - 진단 판정         : [OVERAGE_RUNAWAY_RISK]
  - 세부 분석         : Spend Cap 부재 시 통제되지 않은 초과 토큰 비용 발생 위험
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--billing-account-id`, `--spend-cap-usd`, `--alert-threshold`, `--json` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 용도 |
| :--- | :--- |
| `roles/billing.viewer` | Cloud Billing 계정 지출 한도 및 결제 RBAC 조회 |
| `roles/orgpolicy.policyViewer` | 조직 정책(`constraints/gcp.restrictServiceUsage`) 조회 |
| `roles/serviceusage.serviceUsageViewer` | `generativelanguage.googleapis.com` 활성화 상태 조회 |
| `roles/monitoring.viewer` | 일일 풀링 쿼터 사용률 지표 조회 |

- **Cloud Billing 예산 및 결제 콘솔**: 지출 상한 및 계열사 결제 권한 점검 ( https://console.cloud.google.com/billing )
- **조직 정책 콘솔**: Google AI Studio API 키 발급 차단 정책 적용 ( https://console.cloud.google.com/iam-admin/orgpolicies )
- **핵심 차단 명령**:
  ```bash
  gcloud resource-manager org-policies enable-enforce constraints/gcp.restrictServiceUsage --project=${PROJECT_ID}
  gcloud services disable generativelanguage.googleapis.com --project=${PROJECT_ID} --force
  ```
- **필수 4대 라벨 플래그**: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-overage-guard,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 도입 배경, 성공 지표 및 비즈니스 요구 사항(BR-01~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 FinOps 보안 토폴로지, 감사 시퀀스, 정상 업무 영향도 평가 및 NFR 규약
- [기술 상세 설계서 (TDD)](docs/TDD.md): 전체 CLI 옵션 명세, 환경 변수 폴백, 기능 구현(FR-01~) 및 검증 기준

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 읽기 전용 진단 도구이므로 클라우드 인프라 자원을 생성하지 않는다. 테스트 목적으로 생성한 Cloud Billing 임시 예산(Budgets)은 결제 콘솔 ( https://console.cloud.google.com/billing )의 예산 목록에서 삭제한다.

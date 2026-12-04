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

# Gemini API 비용 및 쿼터 임계치 실시간 경보 자동화 진단기 (`gemini-quota-cost-alert`)

Gemini API 비용 급증 및 예산 임계치 도달 시 Cloud Pub/Sub과 Cloud Functions를 연동하여 실시간 경보를 전송하고 API 쿼터 한도를 자동으로 0으로 차단하는 안전 아키텍처를 검증 및 시뮬레이션하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 비인가 호출이나 코드 루프 오류로 예산 상한을 초과할 때 Gemini API 쿼터를 자동 차단해야 하는 경우
- [ ] 이메일 예산 알림의 대응 지연을 해소하고 Cloud Pub/Sub으로 Slack 및 사내 모니터링 연동을 구성하려는 경우
- [ ] 실제 과금이나 서비스 중단 없이 예산 초과 이벤트 페이로드와 차단 로직을 사전 시뮬레이션하려는 경우

---

## 2. 빠른 시작 (Quickstart)

```bash
# 1단계: 모의 데이터 가상 실행 (GCP 과금 및 권한 불필요)
python diagnose.py --dry-run

# 2단계: 대화형 환경 설정 마법사 실행 (선택 사항, .env 자동 생성)
python diagnose.py --config

# 3단계: 환경 변수 및 gcloud 활성 설정 기반 실시간 진단
python diagnose.py
```

**터미널 진단 출력 미리보기:**
```text
========================================================================
[진단 시작] Gemini API 실시간 비용 및 할당량 경보 아키텍처 점검
  - 프로젝트 ID: sample-project-id
  - Pub/Sub 주제: gemini-cost-alerts
  - 예산 규칙명: gemini-budget-alert
========================================================================
[데모 실행] --dry-run 가상 실행 모드가 활성화되었다.
[표준 처방] 비용 초과 시 자동 할당량(Quota) 차단 Cloud Functions 가이드
```

세부 CLI 옵션(`--billing-account`, `--topic`, `--budget-name` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참조한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 권한 ID | 용도 |
| :--- | :--- | :--- |
| Cloud Billing 관리자 (또는 뷰어) | `roles/billing.costsManager`, `roles/billing.viewer` | 결제 예산 규칙 확인 및 생성 |
| Cloud Pub/Sub 관리자 | `roles/pubsub.admin` | 알림 전달용 Cloud Pub/Sub 주제 생성 및 테스트 |
| Cloud Functions 개발자 | `roles/cloudfunctions.developer` | 자동 차단 Cloud Functions 배포 |

- Cloud Billing 콘솔 ( https://console.cloud.google.com/billing )
- Cloud Pub/Sub 콘솔 ( https://console.cloud.google.com/cloudpubsub )
- Cloud Functions 콘솔 ( https://console.cloud.google.com/functions )
- Cloud Billing Pub/Sub 예산 알림 연동 가이드 ( https://docs.cloud.google.com/billing/docs/how-to/notify )
- 4대 필수 표준 라벨 플래그: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-quota-cost-alert,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 종단간 시퀀스, 보안 경계 및 비기능 규약(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 추적성 매핑, 전체 CLI 옵션, 환경 변수 규격 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

실습 및 테스트 완료 후 불필요한 과금을 방지하기 위해 생성한 리소스를 아래 순서로 정리한다:

```bash
# 1. Pub/Sub 알림 주제 삭제
gcloud pubsub topics delete gemini-cost-alerts --project=YOUR_PROJECT_ID

# 2. Cloud Functions 자동 차단 함수 삭제
gcloud functions delete quota-auto-disable --region=asia-northeast3 --project=YOUR_PROJECT_ID

# 3. 결제 예산 규칙 정리
# Cloud Billing 콘솔 ( https://console.cloud.google.com/billing ) 예산 및 알림 메뉴에서 생성한 예산 규칙 삭제
```

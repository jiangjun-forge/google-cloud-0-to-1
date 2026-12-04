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

# 서비스 계정 유출 긴급 대응 및 감사 로그 역추적기 (service-account-leak-investigator)

유출된 서비스 계정 키의 악용 이력을 Cloud Audit Logs로 전수 추적하고, 위험 키 비활성화 및 Workload Identity Federation(WIF) 전환을 지원하는 보안 긴급 대응 진단 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] GitHub 공개 저장소나 외부 협업 채널에 영구 서비스 계정 키(JSON)가 노출된 정황을 접수했을 때
- [ ] 보안 관제 센터로부터 자격 증명 유출 및 비인가 API 호출 의심 통보를 받았을 때
- [ ] 유출된 서비스 계정의 `Cloud Storage`, `BigQuery`, `Cloud IAM` 접근 및 권한 상승 이력을 타임라인으로 역추적해야 할 때
- [ ] 장기 서비스 계정 키를 안전하게 폐기하고 Workload Identity Federation 체계로 전환하고자 할 때

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

```text
서비스 계정           키 ID               생성 일자        상태       권장 조치
--------------------------------------------------------------------------------
app-backend-sa   7f8b9c0d1e2f...    2025-11-10   ACTIVE   즉시 비활성화(DISABLE) 및 영구 삭제 권장
app-backend-sa   a1b2c3d4e5f6...    2026-05-15   ACTIVE   침해 의심 시점 생성 키, 즉시 삭제 필요
--------------------------------------------------------------------------------
[2단계] 최근 7일간 Cloud Audit Logs 위험 활동 역추적
2026-09-09 07:20:00 UTC  app-backend-sa  iam        SetIamPolicy    198.51.100.45   HIGH
2026-09-09 04:20:00 UTC  data-pipeline-sa storage    get             203.0.113.88    HIGH
진단 요약: 총 5건의 활동 중 고위험(HIGH) 이벤트 3건 탐지
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

상세 CLI 옵션(`--project`, `--service-accounts`, `--days`) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 최소 IAM 권한

| 역할 (Role) | 최소 IAM 권한 |
| :--- | :--- |
| `로그 뷰어(roles/logging.viewer)` | `logging.logEntries.list` |
| `보안 검토자(roles/iam.securityReviewer)` | `iam.serviceAccountKeys.list`, `resourcemanager.projects.getIamPolicy` |

### 핵심 조치 및 참조 링크
- IAM 서비스 계정 콘솔 ( https://console.cloud.google.com/iam-admin/serviceaccounts )
- Cloud Logging 탐색기 ( https://console.cloud.google.com/logs/query )
- Workload Identity Federation 구성 ( https://cloud.google.com/iam/docs/workload-identity-federation )
- 긴급 키 차단: `gcloud iam service-accounts keys disable KEY_ID --iam-account=SERVICE_ACCOUNT_EMAIL` 후 영향도 확인을 거쳐 삭제한다.
- WIF 대체 인프라 생성 시 4대 표준 라벨을 필수로 적용한다:
  `--labels=managed-by=google-cloud-0-to-1,scenario=service-account-leak-investigator,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~) 명세
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, 포렌식 보안 경계 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 상세 옵션, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 진단 도구는 읽기 전용 감사 로그 및 키 상태 점검만 수행하므로 별도의 클라우드 인프라 자원을 생성하지 않는다. 테스트용으로 생성한 서비스 계정 키가 있다면 아래 명령어로 삭제한다:

```bash
gcloud iam service-accounts keys delete KEY_ID --iam-account=SERVICE_ACCOUNT_EMAIL
```

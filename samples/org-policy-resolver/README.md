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

# GCP 조직 정책(Organization Policy) 위반 감사 역추적 및 복구 (org-policy-resolver)

GCP 환경에서 자원 생성 또는 권한 변경 시 발생하는 조직 정책 제약 조건(Constraints) 위반 에러를 Cloud Audit Logs에서 역추적하고, 위반된 제약 조건 ID와 프로젝트 단위 복구 및 우회용 `gcloud` 명령어를 자동 처방하는 진단 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] VM 외부 IP 할당, 서비스 계정 키 생성, 공개 버킷 생성 시 `Failed Precondition (code 9)` 오류와 함께 작업이 거부될 때
- [ ] 복잡한 오류 메시지에서 정확히 어떤 조직 정책 제약 조건(`constraints/...`)에 걸렸는지 신속히 규명해야 할 때
- [ ] 전사 조직 정책을 훼손하지 않고 특정 개발, 테스트 프로젝트에만 예외(`disable-enforce`)를 적용할 `gcloud` 명령어를 확보하고자 할 때

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

```text
[진단 결과] GCP 조직 정책(Organization Policy) 위반 감사 추적 리포트
  - 대상 프로젝트: sample-project-id | 조회 기간: 최근 7일
========================================================================
발견된 조직 정책 위반 실패 내역: 3건
[위반 건 #1]
  - 실패 주체 계정  : security-engineer@company.com
  - 요청 대상 서비스: iam.googleapis.com
  - 실행 실패 액션  : google.iam.admin.v1.CreateServiceAccountKey
  - 실제 오류 내용  : Operation denied by organization policy: constraints/iam.disableServiceAccountKeyCreation violated
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

상세 CLI 옵션(`--project`, `--days`, `--limit`) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 최소 IAM 권한

| 역할 (Role) | 설명 |
| :--- | :--- |
| `로그 뷰어(roles/logging.viewer)` | Cloud Logging 활동 감사 로그 읽기 (진단 필수) |
| `조직 정책 관리자(roles/orgpolicy.policyAdmin)` | 프로젝트 레벨 조직 정책 제약 조건 예외 적용 (복구 시 선택) |

### 핵심 조치 및 참조 링크
- 조직 정책 관리 콘솔 ( https://console.cloud.google.com/iam-admin/orgpolicies )
- Cloud Logging 탐색기 ( https://console.cloud.google.com/logs/viewer )
- 조직 정책 제약 조건 목록 ( https://cloud.google.com/resource-manager/docs/organization-policy/org-policy-constraints )
- 예외 적용 대상 리소스 프로비저닝 시 4대 표준 라벨을 필수로 적용한다:
  `--labels=managed-by=google-cloud-0-to-1,scenario=org-policy-resolver,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~) 명세
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, 보안 경계 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 상세 옵션, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 감사 로그 조회 도구이며 클라우드 상에 영구 자원을 생성하지 않으므로 별도의 자원 정리 작업이 필요하지 않다.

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

# GCP IAM 권한 거부(403) 감사 역추적 및 원클릭 복구 (`iam-permission-resolver`)

Google Cloud IAM 환경에서 발생하는 403 권한 거부(Permission Denied) 실패 이벤트를 감사 로그에서 정밀 역추적하고 서비스별 최소 권한(Least Privilege) IAM 역할 및 즉시 복구 가능한 `gcloud` 명령어를 1분 만에 자동 처방하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 파이프라인이나 서비스에서 `403 Permission Denied` 오류가 발생했으나 정확히 어떤 IAM 역할이 누락되었는지 확인하기 어려운 경우
- [ ] `roles/editor`나 `roles/owner` 같은 과다 권한 부여를 방지하고 최소 권한 역할만 선별 바인딩하려는 경우
- [ ] Cloud Logging 데이터 액세스 감사 로그(`cloudaudit.googleapis.com/data_access`)에서 계정 유형(사용자 vs 서비스 계정)에 맞는 `gcloud` 복구 명령어를 즉시 확보하려는 경우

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
[진단 결과] GCP IAM 권한 거부(403) 감사 추적 및 해결 처방 리포트
  - 대상 프로젝트: sample-project-id
  - 조회 기간: 최근 7일
========================================================================
발견된 권한 거부 실패 내역: 3건
[실패 건 #1]
  - 실패 주체 계정: backend-developer@example.com
  - 요청 대상 서비스: aiplatform.googleapis.com
  - 권장 역할: roles/aiplatform.user
```

세부 CLI 옵션(`--days`, `--limit`, `--project` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참조한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 권한 ID | 용도 |
| :--- | :--- | :--- |
| Cloud Logging 뷰어 (권장) | `roles/logging.viewer` | Cloud Logging 데이터 액세스 감사 로그 읽기 |
| 프로젝트 IAM 관리자 (복구 시) | `roles/resourcemanager.projectIamAdmin` | 추천된 최소 IAM 역할을 계정에 최종 부여 |

- Cloud IAM 관리 콘솔 ( https://console.cloud.google.com/iam-admin/iam )
- Cloud Logging 감사 로그 탐색기 ( https://console.cloud.google.com/logs/query )
- 4대 필수 표준 라벨 플래그: `--labels=managed-by=google-cloud-0-to-1,scenario=iam-permission-resolver,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 종단간 시퀀스, 보안 경계 및 비기능 규약(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 추적성 매핑, 전체 CLI 옵션, 환경 변수 규격 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 감사 로그 읽기 전용 조회 도구이며 클라우드 상에 영구 자원을 생성하지 않으므로 별도의 자원 정리 작업이 필요하지 않다.

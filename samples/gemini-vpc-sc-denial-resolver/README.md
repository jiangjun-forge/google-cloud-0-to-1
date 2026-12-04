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

# Gemini VPC Service Controls 차단 감사 추적 및 처방 (`gemini-vpc-sc-denial-resolver`)

Gemini 및 Vertex AI API 호출 시 발생하는 VPC Service Controls(VPC-SC) 보안 경계 차단 에러를 감사 로그에서 역추적하고 거부 사유 코드별 근본 원인 분석 및 네트워크 수신 허용 규칙을 1분 만에 처방하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 온프레미스 사설망, 하이브리드 클라우드 또는 특정 VPC 서브넷에서 Gemini 호출 시 보안 정책 거부(403)가 발생하는 경우
- [ ] 클라이언트 오류 메시지만으로 수신 규칙(Ingress Rule) 누락인지 경계 분리 문제인지 판별하기 어려운 경우
- [ ] Cloud Logging 정책 감사 로그(`cloudaudit.googleapis.com/policy`)에서 고유 거부 ID(UUID)와 해결 규칙을 즉시 확보하려는 경우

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
[진단 결과] Gemini VPC Service Controls 경계 차단 진단 리포트
  - 대상 프로젝트: sample-project-id
  - 조회 기간: 최근 7일
========================================================================
발견된 VPC-SC 경계 거부 사례: 2건
[거부 사례 #1]
  - 호출 주체 계정: developer-workstation@example.com
  - 대상 서비스   : aiplatform.googleapis.com
  - 거부 사유 코드: NO_MATCHING_INGRESS_POLICY
```

세부 CLI 옵션(`--days`, `--limit`, `--project` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참조한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 권한 ID | 용도 |
| :--- | :--- | :--- |
| Cloud Logging 뷰어 (권장) | `roles/logging.viewer` | Cloud Logging 정책 감사 로그 읽기 |
| 보안 뷰어 (선택) | `roles/iam.securityViewer` | 보안 정책 및 거부 감사 로그 통합 조회 |

- VPC Service Controls 문제 해결사 콘솔 ( https://console.cloud.google.com/security/vpc-service-controls/troubleshooter )
- 서비스 경계 관리 콘솔 ( https://console.cloud.google.com/security/vpc-service-controls )
- VPC Service Controls 수신 및 송신 규칙 공식 가이드 ( https://cloud.google.com/vpc-service-controls/docs/ingress-egress-rules )
- 4대 필수 표준 라벨 플래그: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-vpc-sc-denial-resolver,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 종단간 시퀀스, 보안 경계 및 비기능 규약(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 추적성 매핑, 전체 CLI 옵션, 환경 변수 규격 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 감사 로그 읽기 전용 조회 도구이며 클라우드 상에 영구 자원을 생성하지 않으므로 별도의 자원 정리 작업이 필요하지 않다.

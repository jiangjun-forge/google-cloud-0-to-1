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

# Gemini API 비용 급증 원인 진단 (`gemini-billing-spike`)

데이터 액세스 감사 로그(Audit Logs)가 꺼져 있어도, Cloud Monitoring 기본 지표를 통해 어떤 인증 수단(API 키, 서비스 계정, OAuth)에서 Gemini 호출 비용이 급증했는지 1분 만에 규명하는 진단 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] **비용 급증**: 이번 달 청구서나 예산 알림에서 Gemini(`Vertex AI` 또는 AI Studio) 비용이 예상보다 급증했다.
- [ ] **감사 로그 부재**: BigQuery 감사 로그 내보내기나 데이터 액세스 감사 로그가 비활성화되어 호출 주체 파악이 어렵다.
- [ ] **보안 유출 의심**: 소스 코드, 모바일 앱, 공개 GitHub 저장소에 API 키나 서비스 계정 키가 노출되었는지 신속히 점검해야 한다.

---

## 2. 빠른 시작 (Quickstart)

1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```
```text
[진단 결과] Gemini 사용량 및 비용 급증 원인 분석 리포트 (대상: sample-project-id, 기간: 최근 90일)
총 집계된 API 호출 수: 148,250 건
- apikey:sample-api-key-uid-01                 : 135,200회 (91.2%)
- serviceAccount:gemini-batch-sa@sample-proj.. :  13,050회 ( 8.8%)
상위 호출 메서드: GenerateContent (142,100회), StreamGenerateContent (6,150회)
```

2) 사내 환경 대화형 설정 (선택 사항)
```bash
python diagnose.py --config
```

3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

기본 실행 모드 외의 세부 CLI 호출 옵션 및 테스트 케이스는 [테스트 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 권한 ID | 용도 |
| :--- | :--- | :--- |
| 모니터링 뷰어 (권장) | `roles/monitoring.viewer` | Cloud Monitoring 플랫폼 기본 지표 조회 |
| 뷰어 (기본) | `roles/viewer` | 프로젝트 리소스 및 지표 전반 조회 |

- Google Cloud Console API 및 서비스 사용자 인증 정보 ( https://console.cloud.google.com/apis/credentials )
- Google Cloud Console IAM 및 관리자 서비스 계정 ( https://console.cloud.google.com/iam-admin/serviceaccounts )
- 재발 방지 예산 알림 및 로깅 리소스 생성 시 4대 표준 라벨 필수 적용:
```bash
--labels=managed-by=google-cloud-0-to-1,scenario=gemini-billing-spike,env=sample,created-by=customer-engineer
```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스, `BR -> FR/NFR` 매핑, 기능 및 비기능 설계, 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 Cloud Monitoring 플랫폼 지표 조회 도구이며 클라우드 상에 영구 자원을 생성하지 않으므로 별도의 자원 정리 작업이 필요하지 않다.

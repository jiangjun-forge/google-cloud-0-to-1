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

# Gemini Enterprise 사용자 채택률 분석 및 유휴 라이선스 회수 진단기 (`gemini-enterprise-analytics-exporter`)

전사 배포된 Gemini Enterprise 라이선스의 부서 및 사용자별 실제 활성도 지표를 추출하여 BigQuery 적재 스키마로 가공하고 미사용 유휴 라이선스 회수 대상을 1분 만에 분석하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 전사 단위로 구매한 Gemini Enterprise 라이선스의 실제 부서별 활용도(Active Rate)를 측정할 통합 대시보드가 없다.
- [ ] 라이선스 할당 후 30일 이상 미사용 유휴 계정이 방치되어 매월 불필요한 구독 비용이 누수되고 있다.
- [ ] 계정별 사용 빈도와 활동 등급(`High`, `Moderate`, `Low`, `Dormant`)을 체계적으로 분류한 감사 리포트가 필요하다.
- [ ] Cloud Identity 및 Google Workspace 관리 콘솔의 수동 집계를 BigQuery 자동 분석 파이프라인으로 전환해야 한다.

---

## 2. 빠른 시작 (Quickstart)

1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```
```text
Gemini Enterprise 채택률 및 유휴 라이선스 진단 시작 (프로젝트: sample-project-id)
사용자 이메일           소속 부서      활성일(30d)  프롬프트  등급      회수 대상
user1@example.com       R&D Software   24           412       High      정상 유지
user2@example.com       R&D Software   0            0         Dormant   [회수 권고]
user3@example.com       Marketing      12           140       Moderate  정상 유지
user4@example.com       Marketing      0            0         Dormant   [회수 권고]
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

| 구분 | 필요 역할 / 스코프 | 용도 |
| :--- | :--- | :--- |
| Google Cloud IAM | `roles/bigquery.dataEditor`, `roles/bigquery.jobUser` | BigQuery 테이블 생성 및 지표 적재 |
| Google Cloud IAM | `roles/logging.viewer` | Discovery Engine 대화 감사 로그 조회 |
| Google Workspace | `admin.reports.usage.readonly` | Reports API 사용자 활성도 읽기 |

- Google Cloud Console BigQuery ( https://console.cloud.google.com/bigquery )
- Google Workspace 관리 콘솔 라이선스 관리 ( https://admin.google.com/ac/billing/subscriptions )
- Gemini Enterprise 공식 요금 안내 ( https://cloud.google.com/gemini-enterprise/pricing )
- BigQuery 데이터세트 생성 시 4대 표준 라벨 필수 적용:
```bash
--label=managed-by:google-cloud-0-to-1 --label=scenario:gemini-enterprise-analytics-exporter --label=env:sample --label=created-by:customer-engineer
```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스, `BR -> FR/NFR` 매핑, 기능 및 비기능 설계, 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 기본적으로 읽기 전용 분석을 수행한다. 테스트 목적으로 생성한 BigQuery 데이터세트 및 테이블을 삭제하려면 다음 명령어를 실행한다:
```bash
bq rm -r -f -d [PROJECT_ID]:gemini_analytics
```

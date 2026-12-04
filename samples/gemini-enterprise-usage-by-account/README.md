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

# Gemini Enterprise 공식 프롬프트/응답 로깅 및 계정별 사용량 분석기 (gemini-enterprise-usage-by-account)

Gemini Enterprise app 관리 콘솔의 공식 내장 프롬프트 및 응답 로깅(Prompt & Response Logging) 기능을 활성화하고, BigQuery로 자동 적재되는 로그 데이터를 집계하여 계정별 프롬프트 호출량, 토큰 소모량 및 평균 응답 지연 시간을 1분 만에 분석하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 요구가 있을 때 본 도구를 활용한다:
- [ ] **계정별/부서별 토큰 소모량 추적**: 전사 Gemini Enterprise app 환경에서 부서나 계정별 토큰 소비량을 정밀 측정해 내부 정산하고자 할 때
- [ ] **프롬프트 및 모델 응답 감사**: 보안 감사를 위해 임직원 프롬프트와 모델 응답 텍스트를 BigQuery에 영구 보존하고자 할 때
- [ ] **로깅 프록시 서버 탈피**: 별도 프록시 서버나 복잡한 커스텀 파이프라인 없이 Google 공식 관리형 로깅으로 전환하고자 할 때
- [ ] **토큰 통계 및 지연 시간 분석**: 사용자별 총 토큰량과 평균 응답 지연 시간(Latency)을 단일 SQL로 즉시 확인하고자 할 때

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
[가상 실행] --dry-run 모드가 활성화되어 Gemini Enterprise app 공식 로깅 집계를 시뮬레이션한다.
========================================================================
  Gemini Enterprise 공식 프롬프트 로깅 기반 계정별 토큰 사용량 진단
  - 대상 프로젝트      : sample-project-id
  - BigQuery 데이터세트: gemini_enterprise_logs | 분석 기간: 최근 7일
========================================================================
| 사용자 계정 (User Identity) | 호출 횟수 | 입력 토큰 | 출력 토큰 | 총 토큰 | 평균 지연 |
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`-p`/`--project`, `--dataset`, `-d`/`--days` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 부여 대상 | 용도 |
| :--- | :--- | :--- |
| `roles/bigquery.dataViewer` | 분석 실행 계정 | 수집된 BigQuery 로그 테이블 및 스키마 읽기 |
| `roles/bigquery.jobUser` | 분석 실행 계정 | 계정별 토큰 집계 쿼리 작업(Job) 실행 |

- **Gemini Enterprise 관리 콘솔**: `Settings > Audit & Compliance`에서 프롬프트/응답 로깅 활성화 ( https://gemini.google.com )
- **BigQuery 콘솔**: 수집된 로그 테이블 확인 및 대시보드 연동 ( https://console.cloud.google.com/bigquery )
- **IAM 및 관리자 콘솔**: 분석 담당자 BigQuery 최소 권한 확인 ( https://console.cloud.google.com/iam-admin/iam )
- **필수 4대 라벨 플래그**: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-usage-by-account,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 도입 배경, 성공 지표 및 비즈니스 요구 사항(BR-01~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 로깅 토폴로지, 스트리밍/집계 시퀀스, 보안 경계 및 NFR 규약
- [기술 상세 설계서 (TDD)](docs/TDD.md): 전체 CLI 옵션 명세, 환경 변수 폴백, 기능 구현(FR-01~) 및 검증 기준

---

## 5. 리소스 정리 (Teardown) 안내

1. **Gemini Enterprise app 로깅 비활성화**:
   - Gemini Enterprise app 관리 콘솔 > `[Settings]` > `[Audit & Compliance]`에서 `Prompt & Response Logging` 토글을 OFF로 전환한다.
2. **BigQuery 로그 데이터세트 정리 (선택 사항)**:
   ```bash
   bq rm -r -f -d ${PROJECT_ID}:gemini_enterprise_logs
   ```

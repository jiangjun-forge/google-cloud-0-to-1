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

# Gemini Enterprise 프롬프트 마이너: In-Chat Factory 상류 발굴 엔진 (gemini-enterprise-prompt-miner)

`Gemini Enterprise In-Chat Factory`의 상류(Upstream) 업무 발굴 엔진이다. Gemini Enterprise app에 누적된 사용자 질의 로그를 BigQuery에서 수집하고, 인라인 PII 마스킹과 멀티 턴 세션 묶음 정제를 거쳐 BigQuery 내장 임베딩(`ML.GENERATE_EMBEDDING`) 및 자율 적응형(Auto-K) 군집화를 수행하여 임직원의 3R(반복성, 규칙성, 검색 집약성) 마이크로 업무와 즉시 전환 가능한 사내 도구 및 에이전트 명세를 자동 도출한다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 엔터프라이즈 AI 거버넌스 및 확산 과정에서 아래 요구가 있을 때 본 솔루션을 활용한다:
- [ ] **임직원 프라이버시 보호 및 PII 마스킹**: 질의 로그의 주민번호, 계좌번호, 전화번호, 이메일, IP를 선제 마스킹하고 계정을 비식별화해야 할 때
- [ ] **멀티 턴 대화 세션 묶음 분석**: 후속 질문이 단편으로 쪼개지는 오라우팅을 막고 세션 전체 워크플로우를 하나의 업무 단위로 군집화할 때
- [ ] **BigQuery 단일 임베딩 표준**: 별도 벡터 DB나 외부 SDK 없이 BigQuery `ML.GENERATE_EMBEDDING`만으로 임베딩 파이프라인을 완결할 때
- [ ] **상투적 5대 대분류 탈피**: 설문 기반 대분류를 넘어 Auto-K로 수십 개의 구체적 마이크로 업무와 도구/에이전트 전환 목록을 발굴할 때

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
============================================================================
  Gemini Enterprise 프롬프트 마이너 (3R 마이크로 업무 및 자산화 분석기)
  - 대상 프로젝트: sample-project-id | 리전: asia-northeast3 | 군집: auto
============================================================================
[*] 세션 정제 완료: 49개 원시 질의 -> 24개 대화 세션 (평균 2.0턴)
[*] 프라이버시 보호: 인라인 PII 4건 마스킹 완료 | 최적 군집 수 K=12 결정
[*] BigQuery 내장 임베딩 및 K-Means++ 군집화 완료
  - API 연동 도구(Tool): 6건 | 지식 검색 에이전트(RAG): 4건 | 자율 복구: 2건
[성공] 마크다운 진단 보고서가 저장되었습니다: report.md
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--dataset`, `--days`, `--clusters`, `--input`, `--output` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 역할 ID | 용도 |
| :--- | :--- | :--- |
| **BigQuery Job 사용자** | `roles/bigquery.jobUser` | BigQuery SQL 쿼리 및 내장 임베딩 함수 실행 |
| **BigQuery 데이터 뷰어** | `roles/bigquery.dataViewer` | 프롬프트 감사 로그 테이블 읽기 |
| **Vertex AI 사용자** | `roles/aiplatform.user` | 원격 임베딩 모델(`gemini-embedding-001`) 호출 |
| **서비스 사용량 소비자** | `roles/serviceusage.serviceUsageConsumer` | BigQuery 및 Vertex AI API 할당량 소비 |

- **BigQuery 콘솔**: 감사 로그 데이터셋 및 원격 임베딩 모델 관리 ( https://console.cloud.google.com/bigquery )
- **Cloud Logging 라우터 콘솔**: Discovery Engine 감사 로그 BigQuery 싱크 설정 ( https://console.cloud.google.com/logs/router )
- **감사 로그 싱크 생성 예시**:
  ```bash
  gcloud logging sinks create gemini-audit-sink \
    bigquery.googleapis.com/projects/${PROJECT_ID}/datasets/gemini_logging \
    --log-filter='logName:"logs/cloudaudit.googleapis.com%2Fdata_access" AND protoPayload.serviceName="discoveryengine.googleapis.com"' \
    --project=${PROJECT_ID}
  ```
- **필수 4대 라벨 플래그**: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-prompt-miner,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 도입 배경, 성공 지표 및 비즈니스 요구 사항(BR-01~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 분석 토폴로지, 시퀀스, 512차원 MRL 스위트 스폿 및 PII 보안 경계
- [기술 상세 설계서 (TDD)](docs/TDD.md): 전체 CLI 옵션 명세, 환경 변수 폴백, BigQuery SQL 구현(FR-01~) 및 검증 기준

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 상주 인프라 비용이 발생하지 않는 일회성 분석 실행기다. 분석 완료 후 로컬 산출물만 정리한다:
```bash
rm -f report.md prompts.jsonl
```

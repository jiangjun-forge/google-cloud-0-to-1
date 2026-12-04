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

# BigQuery Data Agent 시맨틱 메타데이터 준비도 진단 및 지능형 보강 도구

BigQuery Data Agent(자연어 기반 SQL 생성, NL2SQL) 도입 시 발생하는 환각(Hallucination)과 테이블 오라우팅 문제를 해결하기 위해, 대상 데이터셋의 테이블 및 컬럼 설명, Knowledge Catalog 데이터 프로파일링 통계, 비즈니스 용어집(Glossary) 계산 공식 바인딩 상태를 100점 만점으로 진단하고 지능적으로 보강하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 또는 개발 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] 자연어 질문 입력 시 BigQuery Data Agent가 유사한 스키마를 가진 다른 테이블을 잘못 조인하거나 참조한다.
- [ ] 컬럼 설명이 비어 있어 LLM이 축약어(`amt`, `diff_qty`, `stat_cd`)의 의미를 임의로 추정하여 조건절을 왜곡한다.
- [ ] 순매출, 할인율 등 비즈니스 계산 공식(`Formula`)이 명시되지 않아 집계 결과가 일관되지 않는다.
- [ ] Knowledge Catalog 데이터 프로파일링(Null 비율, 고유값 목록, 최솟값 및 최댓값)이 수행되지 않아 유효하지 않은 필터 조건이 생성된다.

---

## 2. 빠른 시작 (Quickstart)

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
BigQuery Data Agent 시맨틱 메타데이터 준비도 진단 결과 표 (대상 데이터셋: cymbal_gold)
==========================================================================================
테이블 ID                              테이블 설명       컬럼 설명율      데이터 프로파일   용어집 바인딩
------------------------------------------------------------------------------------------
pos_transactions_gold               X (누락/부실)    2/18 (11%)    X (미수행)     X (미연동)
gold_inventory_reconciliation_ledger X (누락/부실)    1/14 (7%)     X (미수행)     X (미연동)
pos_anomaly_alerts                  O (적합)       3/11 (27%)    O (수집됨)     X (미연동)
historical_transactional_data       X (누락/부실)    0/22 (0%)     X (미수행)     X (미연동)
------------------------------------------------------------------------------------------
종합 준비도 점수: 15.3 / 100.0점 [FAIL]
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--enrich`, `--apply` 등) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 진단 및 보강 최소 IAM 권한

| 역할 (Role) | 권한 (Permission) | 용도 |
| :--- | :--- | :--- |
| `roles/bigquery.metadataViewer` | `bigquery.tables.get`, `bigquery.tables.list` | 데이터셋 및 테이블 스키마, 기존 설명 조회 |
| `roles/bigquery.dataEditor` | `bigquery.tables.update` | 메타데이터 보강(`--apply`) 시 스키마 설명 반영 |
| `roles/dataplex.viewer` | `dataplex.dataScans.get`, `dataplex.dataScans.list` | 데이터 프로파일 스캔 결과 조회 |
| `roles/datacatalog.viewer` | `datacatalog.entries.get`, `datacatalog.glossaries.get` | 비즈니스 용어집 및 엔트리 바인딩 확인 |

### 주요 조치 및 관리 콘솔
- **BigQuery Studio 콘솔**: 스키마 설명 패치 및 테이블 메타데이터 확인 ( https://console.cloud.google.com/bigquery )
- **Knowledge Catalog 데이터 프로파일링 안내**: 통계 지표 자동 스캔 구성 ( https://cloud.google.com/dataplex/docs/data-profiling-overview )
- **Knowledge Catalog Business Glossary 콘솔**: `dataplex_glossary_terms.yaml` 기반 비즈니스 수식 등록 ( https://console.cloud.google.com/dataplex/business-glossaries )
- **리소스 생성 4대 필수 라벨**: 데이터셋, 테이블, 데이터 스캔 생성 시 아래 라벨을 필수로 주입한다.
  ```bash
  --labels=managed-by=google-cloud-0-to-1,scenario=bigquery-data-agent-semantic-enricher,env=sample,created-by=customer-engineer
  ```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스 다이어그램, 보안 경계 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 진단 도구는 스키마 메타데이터만 점검 및 보강하므로 별도의 컴퓨팅 또는 영구 스토리지 과금을 유발하지 않는다. 생성된 샘플 용어집 YAML 파일은 아래 명령어로 삭제한다:

```bash
rm -f dataplex_glossary_terms*.yaml
```

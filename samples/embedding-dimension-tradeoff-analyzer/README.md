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

# 임베딩 벡터 차원 축소에 따른 용량 절감 및 검색 정확도 비교 분석기

Vertex AI 임베딩 모델(한국어/다국어/영어/코드 통합 MRL: `gemini-embedding-001`, 영어/코드 특화: `text-embedding-005`)의 Matryoshka Representation Learning(MRL) 기능을 활용하여, 사내 실데이터(CSV, JSONL, TXT) 또는 1,000건의 비용 최적화 표본을 대상으로 지정된 차원들(기본값: `3072,1536,768,512,256,128`)의 인덱스 용량 절감량과 검색 정확도 손실률 트레이드오프를 1분 만에 비교 분석하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] 자사의 실제 비즈니스 도메인 데이터를 주입하여 차원 축소 시 검색 정확도(Recall) 및 랭킹 품질(MRR) 변화를 정밀 측정해야 한다.
- [ ] 대규모 임베딩 API 비용 누수를 방지하기 위해 표본을 1,000건으로 제한하면서 전사 100만 건 기준 인덱스 RAM 절감량을 산정하고자 한다.
- [ ] 최대 차원(`3072d`)부터 최저 차원(`128d`)까지 일괄 비교하거나 특정 차원 조합만 지정하여 맞춤형 비교표를 도출하고자 한다.
- [ ] BigQuery Vector Search 또는 Vertex AI Vector Search 도입 전 인프라 용량 및 지연 시간 최적화를 위한 정량적 근거가 필요하다.

---

## 2. 빠른 시작 (Quickstart)

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
[2단계] 전체 차원 종합 비교표 (1,000,000건 기준 RAM 절감량 및 정확도 손실)
--------------------------------------------------------------------------------
차원       벡터 용량    인덱스 RAM    용량 절감율   Top-1 정확도  정확도 손실   검색 속도
3072d    12288 B    14.305 GB    기준 (0%)   91.2%       기준점       1.0배
768d     3072 B     3.576 GB     -75.0%      90.6%       -0.6%p      3.9배
256d     1024 B     1.192 GB     -91.7%      86.0%       -5.2%p      11.1배
128d     512 B      0.596 GB     -95.8%      77.4%       -13.8%p     20.7배
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--data-path`, `-d/--dimensions`, `-m/--model`, `-s/--sample-count`, `-n/--projected-vectors` 등) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 진단 실행 최소 IAM 권한

| 서비스 | 필요 역할 (Role) | 최소 IAM 권한 |
| :--- | :--- | :--- |
| `BigQuery` | `roles/bigquery.jobUser` | `bigquery.jobs.create` |
| `Vertex AI` | `roles/aiplatform.user` | `aiplatform.endpoints.predict` |

### 주요 조치 및 관리 콘솔
- **모델 및 차원 적용**: 한국어/다국어 워크로드는 `gemini-embedding-001`을 채택하고 `google-genai` SDK에서 `output_dimensionality` 매개변수로 결정된 차원을 지정한다 (`text-multilingual-embedding-002`는 고정 768차원으로 MRL 미지원).
- **Vertex AI Vector Search 콘솔**: 축소된 차원(`dimension`) 기준 인덱스 생성 및 노드 다운사이징 ( https://console.cloud.google.com/vertex-ai/matching-engine/indexes )
- **리소스 생성 4대 필수 라벨**: Vector Search 인덱스 및 BigQuery 데이터셋 생성 시 아래 라벨을 필수로 주입한다.
  ```bash
  --labels=managed-by=google-cloud-0-to-1,scenario=embedding-dimension-tradeoff-analyzer,env=sample,created-by=customer-engineer
  ```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스 다이어그램, 설계 원리 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 진단 도구는 읽기 전용으로 임베딩 계산만 수행하므로 별도의 클라우드 자원을 생성하지 않는다. 실습용으로 배포한 테스트 Vector Search 인덱스가 있다면 아래 명령어로 삭제한다:

```bash
gcloud ai indexes delete INDEX_ID --region=LOCATION --quiet
```

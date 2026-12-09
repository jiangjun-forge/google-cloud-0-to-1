<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): 임베딩 벡터 차원 축소에 따른 용량 절감 및 검색 정확도 비교 분석기 (As of 2026-10-17)

## 1. 배경 및 목적
Vertex AI 임베딩 모델(한국어/다국어/영어/코드 통합 MRL: `gemini-embedding-001`, 영어/코드 특화: `text-embedding-005`)의 Matryoshka Representation Learning(MRL) 기능을 활용하여, 사내 실데이터(CSV, JSONL, TXT) 또는 1,000건의 비용 최적화 표본을 대상으로 지정된 차원들(기본값: 3072, 1536, 768, 512, 256, 128)을 큰 차원부터 작은 차원까지 일괄 테스트하고 인덱스 용량 절감량과 검색 정확도 손실률 트레이드오프를 1분 만에 비교 분석하는 도구다 (`text-multilingual-embedding-002`는 고정 768차원 모델로 MRL 미지원).

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`embedding-dimension-tradeoff-analyzer`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements, 1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 벤치마크 파라미터 확정** | CLI 인자, `.env`, `gcloud config` 활성 설정 순으로 프로젝트, 리전, 임베딩 모델(`gemini-embedding-001`), 차원 목록, 표본 상한 및 기준 벡터 수를 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **MRL 다차원 검색 정확도(Recall/MRR) 비교 평가** | 기준 최대 차원(`3072d`) 대비 각 축소 차원(`1536d`~`128d`)의 Top-1/Top-3 Recall, MRR 및 검색 레이턴시 변화를 정량 평가하여야 한다. | 필수 (P0) |
| **BR-03** | **전사 벡터 규모 기반 인덱스 RAM 용량 절감량 추산** | 지정된 기준 벡터 수(`--projected-vectors`, 기본 100만 건)를 바탕으로 차원 축소 시 Float32 인덱스 RAM 절감량 및 절감률을 산출하여야 한다. | 필수 (P0) |
| **BR-04** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 Vertex AI 임베딩 API 과금 발생 전 `--dry-run` 플래그로 전 차원 비교 로직을 1초 내에 사전 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-05** | **3대 최적 티어링 권고 및 `output_dimensionality` SDK 코드 제시** | 정확도 대 용량 트레이드오프 결과를 바탕으로 Tier 1/2/3 권장 차원과 `google-genai` SDK 적용 코드를 제시하여야 한다. | 필수 (P0) |
| **BR-06** | **마크다운 벤치마크 리포트(`report.md`) 및 콘솔 경로 생성** | 분석 결과 비교표, SDK 처방 및 Vertex AI Vector Search 콘솔 Bare URL을 `report.md`로 자동 생성하여야 한다. | 권장 (P1) |
| **BR-07** | **사내 거버넌스 4대 표준 리소스 라벨링 준수** | Vector Search 인덱스 및 BigQuery 데이터셋 생성 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=embedding-dimension-tradeoff-analyzer`, `env=sample`, `created-by=customer-engineer`)을 누락 없이 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/aiplatform.user, roles/bigquery.jobUser`) 준수 및 리소스 과금 누수 예방

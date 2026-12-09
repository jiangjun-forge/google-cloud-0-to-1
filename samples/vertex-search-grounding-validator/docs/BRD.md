<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Agent Platform Search 데이터 저장소 색인 및 그라운딩 정합성 진단기 (vertex-search-grounding-validator)

## 1. 배경 및 목적
Agent Platform 및 RAG 파이프라인에서 Cloud Storage 원본 문서와 Agent Platform Search 데이터 저장소(Data Store) 간의 색인 누락, 청킹(Chunking) 실패, 서비스 에이전트 권한 누락 및 Gemini 그라운딩 검색 품질 저하를 1분 만에 일괄 진단하고 처방하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`vertex-search-grounding-validator`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 데이터 저장소/버킷 자동 탐지** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 대상 프로젝트, 리전(`global`), Vertex AI Search 데이터 저장소 ID, 원본 Cloud Storage 버킷 및 프로브 질의를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **원본 대 색인 정합성, 파서, SA 권한 및 그라운딩 점수 진단** | 원본 Cloud Storage 문서 수 대비 색인 완료 비율, 문서 파서(`DIGITAL_PARSER` 대 `LAYOUT_PARSER`), 청킹 단위, Discovery Engine 서비스 에이전트 권한(`roles/storage.objectViewer`) 및 그라운딩 신뢰도를 평가하여 `OK`, `WARNING`, `FAIL`을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 Discovery Engine 및 Cloud Storage 조회 없이 `--dry-run` 모드로 모의 데이터 저장소 2종(`WARNING`, `OK`)의 색인율과 그라운딩 점수 진단 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **델타 재색인, Layout Parser 전환 명령 및 콘솔 가이드 제공** | RAG 운영 실무자가 즉시 적용할 수 있는 `gcloud discovery-engine documents import` 델타 재색인 명령, Layout Parser 전환 가이드 및 콘솔 URL을 제시하여야 한다. | 필수 (P0) |
| **BR-05** | **표준 마크다운 리포트(`report.md`) 자동 생성 및 덮어쓰기** | 색인율, 파서 구성, 그라운딩 신뢰도 및 RAG 개선 처방을 사내 공유 및 복습용 표준 리포트(`report.md`)로 자동 기록 및 갱신하여야 한다. | 필수 (P0) |
| **BR-06** | **사내 거버넌스 4대 필수 라벨링 준수** | Vertex AI Search 데이터 저장소 연계 버킷 및 RAG 파이프라인 리소스 프로비저닝 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: 엔터프라이즈 RAG 검색 파이프라인 색인 및 파서 표준 수립
- **클라우드 개발 및 운영 실무자**: Cloud Storage 원본 대비 색인 누락 및 그라운딩 품질 저하 원인 신속 진단
- **보안 및 비용 거버넌스 담당자**: 최소 읽기 권한(`roles/discoveryengine.viewer`, `roles/storage.objectViewer`) 준수 및 RAG 자산 거버넌스 관리

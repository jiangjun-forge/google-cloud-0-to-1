<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# Gemini Enterprise 자율형 사내 스킬 벌크 팩토리 비즈니스 요구 사항 명세서 (BRD)

본 문서는 정적 카탈로그나 단건 대화형 생성에 의존하지 않고, **실시간 GE App 사용 로그(BigQuery), 사내 제공 문서 및 API 스펙, 실시간 웹 검색(Google Search Grounding)** 3대 소스를 기반으로 원하는 수량(`N`개)의 재사용 업무 스킬(`SKILL.md` / `skillAgentDefinition`)을 중복 없이 일괄(Bulk) 합성하고 GE App 스킬 갤러리(`/r/skills`)에 배치 등록하는 사내 스킬 벌크 팩토리의 비즈니스 요구 사항 명세서(BRD)다.

---

## 1. 추진 배경 및 비즈니스 동기

1. **기본 UI 단건 자유 입력과의 차별화 한계 극복**:
   - Gemini Enterprise app 기본 UI가 이미 자연어 자유 입력 기반의 단건 스킬 생성을 네이티브로 지원한다.
   - 따라서 정적 카탈로그(`catalog.yaml`)를 띄워 놓고 1건씩 생성하는 방식은 기본 UI 대비 차별화가 어려우며, 실제 사내 업무 패턴에 맞춘 대량 일괄 자산화 기능이 필요하다.
2. **3대 실시간 소스 기반의 대량 스킬 합성(Bulk Synthesis)**:
   - 전사 GE App 사용 로그(BigQuery), 사내 규정, 문서 및 OpenAPI 스펙, 또는 실시간 웹 검색에서 반복 업무 단위를 자동 추출하여 10~30개 이상의 표준 `SKILL.md` 및 `skillAgentDefinition` 페이로드를 한 번에 합성 및 등록한다.
3. **사전 중복 차단 및 배치 거버넌스**:
   - 대량 생성 전 `/r/skills` 기등록 슬러그를 선조회하여 중복을 스킵하고, 생성 직후 목록에서 바로 확인할 수 있도록 기본 `ALL_USERS`로 등록한 뒤(`--private` 선택 지원) `batch-id` 단위로 선별 비공개 전환 또는 일괄 회수할 수 있어야 한다.

---

## 2. 핵심 비즈니스 요구 사항 목록 (1 BR = 1 Atomic Concern)

| 요구 사항 ID | 구분 | 핵심 비즈니스 목표 및 요구 명세 |
| :--- | :--- | :--- |
| **BR-01** | Zero-Catalog 다중 소스 벌크 스킬 생성 | 정적 카탈로그 파일에 의존하지 않고, `--source`(`logs`, `docs`, `web`, 선택: `github-skills`)와 생성 수량(`--count N`) 지정만으로 원하는 개수의 업무 스킬(`SKILL.md` / `skillAgentDefinition`)을 일괄 합성 및 배포할 수 있어야 한다. |
| **BR-02** | 실시간 GE App Usage 로그 기반 Top-N 발굴 | BigQuery에 적재된 GE App 감사/사용 로그(`--source=logs`)에서 인라인 PII 마스킹 후 빈출 반복 업무 Top-N을 추출해 재사용 스킬 세트로 벌크 변환해야 한다. |
| **BR-03** | 사내 제공 소스 기반 업무 분해 합성 | 사내 규정집, Markdown/텍스트 문서, OpenAPI 스펙 또는 프롬프트 시트(`--source=docs`)를 분석해 독립 실행 가능한 N개의 스킬로 일괄 분해 합성해야 한다. |
| **BR-04** | 실시간 웹 검색 기반 업종별 즉석 벌크 합성 | 로그나 사내 문서가 없는 초기 PoC 환경에서도 업종/도메인 질의(`--source=web`)만으로 실시간 Google Search Grounding을 수행해 최신 표준 업무 스킬 N개를 즉석 합성해야 한다. |
| **BR-05** | 기본 전사 노출(`ALL_USERS`) 및 선별 비공개/회수 | 벌크 생성된 스킬은 요청자가 즉시 `/r/skills`에서 확인할 수 있도록 기본 `ALL_USERS`로 등록하며(`--private` 선택 지원), `batch-id` 단위로 선별 비공개 전환(`PRIVATE`) 또는 `--cleanup-batch` 일괄 회수가 가능해야 한다. 일반 임직원(Zero IAM)용이므로 최소 권한 대행 SA(`roles/discoveryengine.editor`)를 사용한다. |
| **BR-06** | 표준 `SKILL.md` 및 `skillAgentDefinition` 컴파일 | 합성된 모든 스킬을 GE App 스킬 갤러리(`/r/skills`) 호환 규격인 `SKILL.md` 본문(무학습, PII 보호 및 환각 방지 포함)과 `skillAgentDefinition` JSON 페이로드로 자동 변환해야 한다. |
| **BR-07** | 표준 리소스 라벨링 적용 의무화 | 자원 추적성과 비용 관리를 위해 생성되는 Cloud Storage 아티팩트 및 관련 리소스에 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)과 배치 식별자를 필수로 주입하여야 한다. |
| **BR-08** | 사전 슬러그/ID 중복 제거 게이트 | 벌크 합성 전 `/r/skills` 기등록 목록을 선조회하여 3계층 소문자 케밥 케이스 슬러그(`[domain]-[task]-[action]`)가 일치하는 항목은 자동 스킵 또는 병합하여 덮어쓰기를 방지하여야 한다. |
| **BR-09** | 폐쇄망 및 외부 장애 회복 탄력성 | 외부 웹 검색이나 BigQuery 로그 조회가 제한되는 환경에서도 2.0초 타임아웃과 결정론적 폴백 시드를 적용해 프로세스 멈춤 없이 안전하게 동작해야 한다. |

---

## 3. 기대 효과 및 정량/정성 지표

1. **사내 업무 스킬 카탈로그 구축 기간 단축**:
   - 단건 수작업 대신 실사용 로그나 사내 문서 한 번의 입력으로 10~30개 표준 스킬을 단일 배치로 즉시 생성 및 배포한다.
2. **GE App 스킬 갤러리(`/r/skills`) 중심의 실수요 기반 자산화**:
   - 정적 카탈로그가 아닌 실제 임직원 질의 로그와 사내 문서에 근거한 슬래시 커맨드(`/슬러그`)를 공급하여 현업 활용도를 높인다.
3. **안전한 대량 배포 및 회수 통제**:
   - 사전 슬러그 중복 제거와 `PRIVATE` 배치 검토 게이트를 통해 대량 생성 시에도 좀비 스킬 난립을 원천 차단한다.

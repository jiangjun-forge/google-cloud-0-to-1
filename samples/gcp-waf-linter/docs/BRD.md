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

# 비즈니스 요구 사항 명세서 (BRD): Google Cloud Well-Architected Framework(WAF) 명세 린터 (`gcp-waf-linter`) (As of 2026-11-19)

## 1. 배경 및 목적
AI 에이전트를 활용한 Spec-Driven Development 환경에서는 문서의 문장과 형식은 유려하지만, 실제 엔터프라이즈 운영에 필수적인 비기능 요구 사항(보안 경계, 읽기 전용 에이전트 권한 분리, 비용 상한, 장애 격리)이 누락되거나 원시 자료에 없는 SLA 수치가 임의로 생성(환각)되는 문제가 빈번하다.

본 미니 프로젝트(`gcp-waf-linter`)는 기업과 프로젝트마다 상이한 파일 명명 관례에 구애받지 않고 사용자가 지정한 경로의 모든 마크다운(`*.md`) 명세 문서를 일괄 입력받아 (1) 요구 사항 ID 교차 참조 및 모순 해소 여부, (2) 원문 근거 대비 미태깅 추정 수치 검출, (3) 에이전트 제어 경계(Read-Only vs 실행 서비스 분리, HITL, 양방향 마스킹), (4) Google Cloud Well-Architected Framework(WAF) 및 SAIF 기반 7대 아키텍처 차원 실전 체크리스트, (5) 명세 내부 논리 모순, 가독성, 비식별화 및 정규 명칭 준수 여부를 25개 항목 100점 만점으로 자동 채점하여 평가 리포트(`report.md`)를 산출하는 정적 린터다.

---

## 2. 핵심 비즈니스 요구 사항 (1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **지정 경로 `*.md` 전수 수집 및 계층형 설정** | `--path` 인자 또는 기본 탐색 경로 하위의 모든 마크다운(`*.md`) 명세 문서를 파일명 관례에 구애받지 않고 일괄 수집하여야 한다. | 필수 (P0) |
| **BR-02** | **요구 사항 ID 교차 참조 정적 검증** | 수집된 `*.md` 명세 내에서 정의된 `BR-*`, `REQ-*`, `PRD-*`, `FR-*`, `NFR-*`, `CON-*` 식별자가 누락 없이 교차 참조되는지 정적 검증하여야 한다. | 필수 (P0) |
| **BR-03** | **명세 내부 논리 모순 교차 검출** | 명세 문서 간 상충하는 설계 선언(`Read-Only` 대 직접 DML, PII 마스킹 대 원문 로깅, SLA 대 동기 타임아웃 역전 등)을 자동 검출하여야 한다. | 필수 (P0) |
| **BR-04** | **수치 근거성(`(Proposed)`) 및 가독성 평가** | 지연 시간, 비용, 동시성 목표 수치의 출처 또는 `(Proposed)` 표기 누락과 180자 초과 장문 만연체, 헤딩 계층 건너뛰기, 모호어를 탐지하여야 한다. | 필수 (P0) |
| **BR-05** | **WAF 7대 아키텍처 차원 25개 루브릭 채점** | 자율성 경계, Agent 토폴로지, SAIF 보안, 신뢰성, 관측성, 경제성, ADR 7대 차원 25개 항목을 100점 만점으로 정량 채점하여야 한다. | 필수 (P0) |
| **BR-06** | **최신 Google Cloud 스택 업그레이드 및 보안 잔존 감사** | 설계 문서 내 개인 식별 정보(PII), 시크릿 패턴, 구형 제품 명칭, 퇴역 AI 모델, 구형 SDK 잔존 여부를 감사하고 최신 업그레이드 가이드를 제시하여야 한다. | 필수 (P0) |
| **BR-07** | **가상 실행(`--dry-run`) 스모크 테스트 지원** | 외부 API 호출이나 과금 없이 결함이 포함된 모의 표본으로 25개 루브릭 채점을 즉시 시연하고 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-08** | **평가 리포트 산출 및 4대 표준 라벨링 감사** | 채점 결과와 보완 처방을 `report.md` 및 JSON 형식으로 출력하고, 설계서 내 4대 표준 리소스 라벨링(`managed-by`, `scenario`, `env`, `created-by`) 준수 여부를 점검하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **클라우드 및 AI 아키텍트 (`#Architect`)**: 구현 착수 전 프로젝트 명세 문서군(`*.md`)의 엔터프라이즈 완성도 게이트 검증
- **보안 및 거버넌스 검토자 (`#SecOps`)**: 읽기 전용 에이전트 경계, 양방향 PII 마스킹, 감사 로그(WORM) 및 키 관리 통제 누락 점검
- **개발 리드 및 FinOps 담당자 (`#Developer`, `#FinOps`)**: 추적성 매트릭스 정합성 확인 및 토큰/스캔 비용 상한 및 라벨링 누락 사전 차단

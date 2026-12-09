<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): 구형 Gemini SDK 탐색 및 신규 SDK 마이그레이션 진단기 (`gemini-legacy-sdk-scanner`)

## 1. 배경 및 목적
소스 코드 내 구형 Gemini SDK(`google.generativeai` 또는 `vertexai.generative_models`) 호출 부위를 정적 탐색하고 최신 Google 공식 통일 SDK인 **`google-genai`로의 마이그레이션 가이드를 1분 만에 제공**하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gemini-legacy-sdk-scanner`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 스캔 경로 확정** | CLI 인자, `.env`, 기본 디렉터리(`.`) 순으로 스캔 대상 소스 경로를 자동 확정하여 수동 설정 오류를 줄여야 한다. | 필수 (P0) |
| **BR-02** | **구형 Gemini SDK 정적 탐색** | 사내 저장소의 `.py`, `.sh`, `.ipynb` 파일에서 구형 SDK(`google.generativeai`, `vertexai.generative_models`) 호출 위치와 행 번호를 읽기 전용으로 정적 검출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 로컬 저장소 스캔이나 클라우드 호출 전 `--dry-run`으로 내장 모의 취약 코드 기반 진단을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **신규 `google-genai` 마이그레이션 가이드 및 리포트 생성** | 검출된 레거시 호출마다 최신 통일 SDK(`google-genai`) 전환 스니펫과 콘솔 및 정리 절차를 포함한 표준 리포트(`report.md`)를 자동 생성하여야 한다. | 필수 (P0) |
| **BR-05** | **표준 리소스 라벨링 적용 의무화** | 사내 거버넌스, FinOps 비용 배분 및 자원 추적성을 위해 신규 SDK 기반 마이그레이션 파이프라인 및 클라우드 리소스 생성 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: 멀티 프로젝트 SDK 표준 수립 및 마이그레이션 정합성 검증
- **클라우드 개발 및 운영 실무자**: 애플리케이션 저장소 내 레거시 Gemini SDK 호출부 신속 점검 및 전환
- **보안 및 비용 거버넌스 담당자**: 무권한 읽기 전용 스캔 원칙 준수 및 리소스 라벨링 거버넌스 관리

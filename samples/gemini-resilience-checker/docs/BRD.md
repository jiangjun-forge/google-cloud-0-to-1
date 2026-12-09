<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Gemini API 복원력 패턴 자가 진단 (`gemini-resilience-checker`)

## 1. 배경 및 목적
Gemini API 호출 소스 코드에서 429 과부하 에러와 일시적 네트워크 장애를 방어하기 위한 **지수 백오프, 지터(무작위 대기), 최대 재시도 제약, 폴백 모델 체인 구비 여부를 1분 만에 정적 진단**하고 표준 처방 코드를 제시하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gemini-resilience-checker`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 스캔 경로 확정** | CLI 인자, `.env`, `gcloud config` 및 기본 디렉터리(`.`) 순으로 정적 분석 대상 경로와 프로젝트를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **Gemini API 4대 복원력 패턴 정적 진단** | 소스 코드 내 Gemini 호출부에서 지수 백오프, 무작위 지터(Full Jitter), 최대 재시도 제한, 폴백 모델 체인 구비 여부를 정적 검사하여 누락 위험을 식별하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 로컬 저장소 스캔이나 클라우드 호출 전 `--dry-run`으로 내장 취약 코드 표본 기반 진단 리포트를 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **Tenacity 표준 처방 코드 및 리포트 생성** | 개발 실무자가 즉시 적용할 수 있는 Tenacity 복원력 데코레이터 처방 코드, 콘솔 안내 및 복습용 표준 리포트(`report.md`)를 자동 생성하여야 한다. | 필수 (P0) |
| **BR-05** | **사내 거버넌스 4대 필수 라벨링 준수** | 연관 클라우드 인프라 자원 배포 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: 멀티 프로젝트 AI 호출 복원력 아키텍처 표준 수립 및 정합성 검증
- **클라우드 개발 및 운영 실무자**: 백엔드 서비스 내 429/503 장애 방어 패턴 신속 점검 및 코드 개선
- **보안 및 비용 거버넌스 담당자**: 무권한 읽기 전용 스캔 원칙 준수 및 리소스 라벨링 거버넌스 관리

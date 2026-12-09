<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Gemini Enterprise 사내망 방화벽 FQDN 연결 진단기 (`gemini-enterprise-fqdn-checker`)

## 1. 배경 및 목적
사내망 보안 정책상 와일드카드 도메인 등록이 불가한 환경에서 Gemini Enterprise App 정상 구동에 필요한 필수 코어 API, 인증, 정적 에셋 FQDN의 아웃바운드 443 및 DNS 연결성을 1분 만에 일괄 진단하고 방화벽 허용 명세를 자동 생성하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gemini-enterprise-fqdn-checker`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 카테고리, 타임아웃 필터 탐지** | CLI 인자(`--category`, `--timeout`, `-p`/`--project`), `.env`, `gcloud config` 순으로 진단 대상 카테고리와 소켓 타임아웃을 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **Exact FQDN 병렬 DNS 해석 및 TCP 443 TLS 진단** | 와일드카드 배제 정책 하에서 Core API, Auth & Session, Static Assets, User Content 4대 범주의 정확한 FQDN에 대해 DNS 해석과 TCP 443 TLS 핸드셰이크를 병렬 계측하여 `PASS`/`FAIL`을 판정하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(`--dry-run`) 기반 무통신 사전 검증** | 외부 소켓 통신이나 GCP 권한 없이 모의 방화벽 차단 시나리오로 1초 이내에 진단 파이프라인을 사전 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-04** | **자동화 파이프라인 연계용 JSON 구조화 출력** | `--json` 플래그 지정 시 카테고리별 FQDN 연결성 상태 및 RTT 측정 결과를 유효한 JSON 포맷으로 표준 출력하여야 한다. | 필수 (P0) |
| **BR-05** | **방화벽 허용 명세, SWG 화이트리스트 및 `report.md` 생성** | 차단된 FQDN 목록, SWG 프록시 허용 목록 및 Cloud Next Generation Firewall `gcloud` 규칙 명령어를 `report.md`로 자동 기록하여야 한다. | 필수 (P0) |
| **BR-06** | **방화벽 정책 리소스 4대 표준 라벨링 준수** | 방화벽 정책 및 관련 네트워크 리소스 생성 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-fqdn-checker`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/compute.securityAdmin`) 준수 및 리소스 과금 누수 예방

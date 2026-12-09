<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): 서울 워크로드 대체 Compute Engine GPU 및 인프라 리전 레이턴시/가용성 프로브 (`gce-region-latency-probe`)

## 1. 배경 및 목적
서울 리전(asia-northeast3) GPU 및 고성능 인스턴스 재고 부족 시 100ms 미만 지연 시간(RTT)을 충족하는 인접 대안 리전(도쿄, 오사카, 대만, 싱가포르)의 네트워크 레이턴시와 GPU 가용성을 1분 만에 종합 측정하고 최적 배포 리전을 추천하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gce-region-latency-probe`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements, 1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 프로브 파라미터 확정** | CLI 인자, `.env`, `gcloud config` 활성 설정 순으로 프로젝트, 허용 최대 RTT 임계치(`--threshold-ms`) 및 목표 GPU 기종(`--gpu-type`)을 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **APAC 인접 리전 병렬 TCP RTT 계측 및 SLA 판정** | 도쿄, 오사카, 대만, 싱가포르 및 비교군(`us-central1`) 엔드포인트에 병렬 TCP 3-Way Handshake RTT를 측정하고 SLA 충족 여부를 판정하여야 한다. | 필수 (P0) |
| **BR-03** | **목표 GPU 가용성 교차 필터링 및 대체 리전 순위화** | 리전별 GPU 가용성 카탈로그(`H100`, `A100`, `L4`, `G4`)와 실측 RTT를 결합해 최적 대체 배포 리전을 순위화하여야 한다. | 필수 (P0) |
| **BR-04** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 네트워크 프로빙 없이 `--dry-run` 플래그로 벤치마크 시뮬레이션과 순위화 로직을 1초 내에 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-05** | **대체 리전 배포 가이드 및 `report.md` 자동 생성** | 운영 실무자가 즉시 실행할 수 있는 대체 리전 배포 명령어, 자원 정리 안내 및 표준 마크다운 리포트(`report.md`)를 자동 생성하여야 한다. | 권장 (P1) |
| **BR-06** | **자동화 파이프라인 연계용 JSON 구조화 출력** | `--json` 플래그 실행 시 리전별 RTT, SLA 판정 및 지원 GPU 목록을 유효한 JSON 형식으로 표준 출력하여야 한다. | 권장 (P1) |
| **BR-07** | **사내 거버넌스 4대 표준 리소스 라벨링 준수** | 대체 리전 Compute Engine 배포 가이드에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gce-region-latency-probe`, `env=sample`, `created-by=customer-engineer`)을 필수로 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/compute.viewer`) 준수 및 리소스 과금 누수 예방

<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Cloud NAT 포트 고갈 및 사일런트 패킷 드롭 진단기 (As of 2026-10-17)

## 1. 배경 및 목적
GKE 클러스터 및 Compute Engine 환경에서 외부 API 호출 시 발생하는 간헐적 타임아웃 장애의 근본 원인을 규명하기 위해, Cloud NAT의 동적 포트 할당(DPA) 확장 지연과 자원 고갈 패킷 드롭(OUT_OF_RESOURCES)을 1분 만에 교차 진단하고 최적의 최소 할당 포트와 커널 재시도 파라미터를 도출하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`cloud-nat-port-exhaustion-guard`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements, 1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 Cloud NAT 대상 자동 확정** | CLI 인자, `.env`, `gcloud config` 활성 설정 및 대화형 번호 선택기를 통해 점검 대상 프로젝트, 리전, Cloud Router, Cloud NAT 게이트웨이를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **Cloud NAT DPA 및 패킷 드롭 텔레메트리 교차 진단** | Cloud NAT 구성(`minPortsPerVm`, DPA 활성화)과 Cloud Monitoring 시계열(`allocated_ports`, `dropped_sent_packets_count`)을 교차 분석해 `CRITICAL`/`WARNING`/`PASS` 등급을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 GCP 과금이나 변경 발생 전 `--dry-run` 플래그로 내장 시뮬레이션 데이터를 통해 진단 로직을 1초 내에 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-04** | **DPA 최소 포트 상향 및 커널 재시도 복구 처방 제시** | 포트 고갈 완화를 위한 `--min-ports-per-vm` 상향 `gcloud` 명령어와 Linux 커널 `net.ipv4.tcp_syn_retries` 튜닝 가이드를 제시하여야 한다. | 필수 (P0) |
| **BR-05** | **마크다운 진단 리포트(`report.md`) 및 콘솔 조치 경로 생성** | 운영 실무자가 즉시 공유하고 조치할 수 있도록 표준 마크다운 리포트(`report.md`)와 Google Cloud 콘솔 Bare URL을 자동 생성하여야 한다. | 권장 (P1) |
| **BR-06** | **사내 거버넌스 4대 표준 리소스 라벨링 준수** | 네트워크 인프라 리소스 생성 가이드에서 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=cloud-nat-port-exhaustion-guard`, `env=sample`, `created-by=customer-engineer`)을 누락 없이 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/compute.networkViewer, roles/monitoring.viewer`) 준수 및 리소스 과금 누수 예방

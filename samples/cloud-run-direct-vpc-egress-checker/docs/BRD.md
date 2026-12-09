<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Cloud Run Direct VPC Egress 구성 및 네트워크 연결성 진단기 (As of 2026-10-17)

## 1. 배경 및 목적
Cloud Run 환경에서 Serverless VPC Access 커넥터의 병목과 인스턴스 비용을 제거하기 위한 Direct VPC Egress 구성 상태, 서브넷 가용 IP 고갈 위험, Private Google Access 및 Cloud NAT 라우팅 정합성을 1분 만에 일괄 진단하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`cloud-run-direct-vpc-egress-checker`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements, 1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 점검 대상 서비스 확정** | CLI 인자, `.env`, `gcloud config` 활성 설정 순으로 대상 프로젝트, 리전 및 단일/전수 점검 대상 Cloud Run 서비스를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **Cloud Run 이그레스 구성 유형 분류** | 리전 내 Cloud Run 서비스가 레거시 Serverless VPC Access 커넥터(`CONNECTOR`)를 사용하는지 Direct VPC Egress(`DIRECT_VPC`)를 사용하는지 분류하여야 한다. | 필수 (P0) |
| **BR-03** | **서브넷 CIDR 가용 IP 고갈 위험 진단** | Direct VPC Egress 연결 서브넷의 CIDR 가용 IP 수와 서비스 `maxScale` 설정을 대조해 스케일 아웃 시 IP 고갈 위험을 판별하여야 한다. | 필수 (P0) |
| **BR-04** | **Private Google Access 및 Cloud NAT 라우팅 정합성 점검** | 대상 서브넷의 `privateIpGoogleAccess` 활성화 여부와 `all-traffic` 라우팅 서비스의 Cloud NAT 게이트웨이 매핑 정합성을 검증하여야 한다. | 필수 (P0) |
| **BR-05** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 GCP 과금이나 변경 발생 전 `--dry-run` 플래그로 4개 모의 서비스 시나리오를 1초 내에 사전 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-06** | **Direct VPC 전환 및 네트워크 복구 CLI 처방 제공** | `--clear-vpc-connector` 전환 명령, `--enable-private-ip-google-access` 활성화 명령 및 Cloud NAT 생성 복구 처방을 제공하여야 한다. | 필수 (P0) |
| **BR-07** | **마크다운 진단 리포트(`report.md`) 및 콘솔 경로 생성** | 운영 실무자가 즉시 공유하고 조치할 수 있도록 표준 마크다운 리포트(`report.md`)와 Google Cloud 콘솔 Bare URL을 자동 생성하여야 한다. | 권장 (P1) |
| **BR-08** | **사내 거버넌스 4대 표준 리소스 라벨링 준수** | Cloud Run 서비스 전환 및 테스트 리소스 가이드에서 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=cloud-run-direct-vpc-egress-checker`, `env=sample`, `created-by=customer-engineer`)을 누락 없이 주입하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: 멀티 프로젝트 아키텍처 표준 수립 및 설정 정합성 검증
- **클라우드 개발 및 운영 실무자 (`#Developer`)**: 배포 파이프라인 및 운영 리소스 상태 신속 점검
- **보안 및 비용 거버넌스 담당자 (`#FinOps`, `#SecOps`)**: 최소 권한 원칙(`roles/compute.networkViewer, roles/run.viewer`) 준수 및 리소스 과금 누수 예방

<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): GKE 소스 IP(Client IP) 보존 및 SNAT/부하 불균형 진단기 (`gke-source-ip-snat-guard`)

## 1. 배경 및 목적
GKE 환경에서 Internal/External Passthrough NLB를 경유하여 인입되는 트래픽의 출발지 IP(Client IP) 유실(kube-proxy 2-Hop SNAT) 현상과 externalTrafficPolicy: Local 전환 시 발생하는 파드 부하 불균등(Pod Hotspotting) 위험을 1분 만에 자동 진단하고 최적 k8s 매니페스트를 처방하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gke-source-ip-snat-guard`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 GKE 대상 자동 탐지** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 프로젝트, 리전, GKE 클러스터 및 네임스페이스 필터를 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **소스 IP SNAT 유실 및 파드 핫스팟 정밀 진단** | LoadBalancer Service의 `externalTrafficPolicy`, Weighted Load Balancing 애노테이션, 노드당 파드 분포 편차를 교차 점검하여 `HEALTHY`, `WARNING`, `CRITICAL` 등급을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 GKE 클러스터 접속 없이 `--dry-run` 모드로 3종 모의 서비스 시나리오와 진단 판정 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **Kubernetes 패치 YAML 처방 및 표준 리포트 생성** | 운영 실무자가 즉시 적용할 수 있는 `kubectl patch` 명령어, Weighted LB 서비스 YAML, `topologySpreadConstraints` 템플릿 및 표준 리포트(`report.md`)를 자동 생성하여야 한다. | 필수 (P0) |
| **BR-05** | **사내 거버넌스 4대 필수 라벨링 준수** | GKE 클러스터 및 LoadBalancer 리소스 생성 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: GKE Passthrough NLB 원본 Client IP 보존 및 Weighted LB 표준 수립
- **클라우드 개발 및 운영 실무자**: kube-proxy 2-Hop SNAT 및 Pod Hotspotting 장애 원인 신속 점검
- **보안 및 비용 거버넌스 담당자**: 최소 읽기 권한(`roles/container.viewer`) 준수 및 보안 감사 로그 원본 IP 추적성 확보

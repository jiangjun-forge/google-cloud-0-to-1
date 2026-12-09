<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): GKE Ingress 및 Gateway 502 Bad Gateway 원인 체인 역추적기 (`gke-ingress-502-resolver`)

## 1. 배경 및 목적
GKE 클러스터의 파드가 정상 기동 중임에도 외부 또는 내부 HTTP(S) 로드 밸런서에서 간헐적 또는 전면적으로 반환되는 502 Bad Gateway 오류의 4대 원인(헬스 체크 방화벽 차단, 프로브 경로 불일치, NEG Pod Readiness Gate 미충족, Keepalive 타임아웃 역전)을 1분 만에 교차 진단하고 복구 YAML 및 방화벽 명령을 도출하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`gke-ingress-502-resolver`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 GKE 대상 자동 탐지** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 프로젝트, 리전, GKE 클러스터, 네임스페이스 및 Ingress 대상을 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **502 Bad Gateway 4대 원인 체인 교차 진단** | 헬스 체크 방화벽 대역, 프로브 경로 일치성, NEG Pod Readiness Gate 및 Keepalive 타임아웃 역전 4대 원인을 교차 점검하여 정상(`PASS`), 주의(`WARNING`), 위험(`CRITICAL`) 등급을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 GKE 클러스터 접속이나 API 호출 없이 `--dry-run` 모드로 4대 결함 시나리오와 복구 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **복구 YAML, 방화벽 명령 및 표준 리포트 생성** | 운영 실무자가 즉시 적용할 수 있는 `BackendConfig` 복구 YAML, 방화벽 허용 명령, 콘솔 조치 URL 및 복습용 표준 리포트(`report.md`)를 자동 생성하여야 한다. | 필수 (P0) |
| **BR-05** | **사내 거버넌스 4대 필수 라벨링 준수** | GKE 클러스터 및 방화벽 규칙 등 인프라 자원 생성 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: GKE Container-native NEG 및 ALB 트래픽 안정성 표준 수립
- **클라우드 개발 및 운영 실무자**: GKE Ingress 및 Gateway 502 Bad Gateway 장애 원인 신속 역추적
- **보안 및 비용 거버넌스 담당자**: 최소 읽기 권한(`roles/compute.networkViewer`, `roles/container.viewer`) 준수 및 방화벽 정책 감사

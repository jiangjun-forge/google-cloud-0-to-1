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

# GKE 소스 IP(Client IP) 보존 및 SNAT/부하 불균형 진단기 (`gke-source-ip-snat-guard`)

GKE 환경에서 Internal/External Passthrough NLB를 경유해 인입되는 트래픽의 출발지 IP(Client IP) 유실(kube-proxy 2-Hop SNAT) 현상과 `externalTrafficPolicy: Local` 전환 시 발생하는 파드 부하 불균등(Pod Hotspotting) 위험을 1분 만에 자동 진단하고 최적 Kubernetes 매니페스트를 처방하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] GKE 백엔드 파드 로그에 클라이언트 실제 IP 대신 워커 노드 내부 IP가 간헐적으로 기록되는 경우
- [ ] 개인 정보 보호법 및 금융 보안 감사상 접속자 원본 Client IP 추적이 필수인 환경에서 IP 유실이 발생하는 경우
- [ ] `externalTrafficPolicy: Cluster` 설정으로 인해 파드 미배치 노드 경유 시 kube-proxy 2-Hop SNAT가 발생하는 경우
- [ ] `externalTrafficPolicy: Local` 전환 후 노드별 파드 수 불균등으로 특정 파드 부하 집중(Pod Hotspotting)이 발생하는 경우

---

## 2. 빠른 시작 (Quickstart)

```bash
# 1단계: 모의 데이터 가상 실행 (클러스터 접속 및 권한 불필요)
python diagnose.py --dry-run

# 2단계: 대화형 환경 설정 마법사 실행 (선택 사항, .env 자동 생성)
python diagnose.py --config

# 3단계: 환경 변수 및 gcloud 활성 설정 기반 실시간 진단
python diagnose.py
```

**터미널 진단 출력 미리보기:**
```text
GKE 소스 IP(Client IP) 보존 및 SNAT 상태 진단 시작 (프로젝트: sample-project-id, 클러스터: prod-core-cluster)
=========================================================================================================
네임스페이스/서비스                         LB 유형                    extPolicy    노드/파드          심각도
---------------------------------------------------------------------------------------------------------
ingress-gateway/kong-proxy-internal Internal Passthrough NLB Cluster      3노드/2파드        CRITICAL
ingress-nginx/nginx-ingress-external External Passthrough NLB Local        3노드/4파드        WARNING
billing/payment-api-service        Internal Passthrough NLB Local        3노드/6파드        HEALTHY
```

세부 CLI 옵션(`--cluster`, `--location`, `--namespace`, `--json` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참조한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 서비스 | 필요 역할 (Role) | 최소 IAM 권한 |
| :--- | :--- | :--- |
| GKE | `roles/container.viewer` | `container.services.get`, `container.services.list`, `container.pods.list` |

- GKE 내부 부하 분산기 소스 IP 보존 가이드 ( https://docs.cloud.google.com/kubernetes-engine/docs/how-to/internal-load-balancing )
- GKE 가중치 로드 밸런싱 구성 안내 ( https://docs.cloud.google.com/kubernetes-engine/docs/how-to/load-balance-ingress )
- Kubernetes Service 소스 IP 보존 개념 ( https://kubernetes.io/docs/tutorials/services/source-ip/ )
- 4대 필수 표준 라벨 플래그: `--labels=managed-by=google-cloud-0-to-1,scenario=gke-source-ip-snat-guard,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 종단간 시퀀스, SNAT/Hotspotting 설계 원리 및 비기능 규약(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 추적성 매핑, 전체 CLI 옵션, 환경 변수 규격 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 읽기 전용 진단 스크립트이므로 자체적으로 클라우드 리소스를 생성하지 않는다. 테스트용 LoadBalancer 서비스를 생성한 경우 아래 명령으로 삭제한다:

```bash
kubectl delete svc [TEST_SERVICE_NAME] -n [NAMESPACE]
```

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

# Multi-Cluster GKE Inference Gateway 라우팅 및 L7 제어 평면 진단기 (`gke-multi-cluster-inference-gateway`)

대규모 AI/LLM 서빙 환경에서 여러 리전과 멀티 클라우드에 분산된 Kubernetes GPU 클러스터 운영 시, 기존 다계층 Istio 메시 중계로 인한 TTFT 지연과 GKE Fleet 라이선스 비용 누수를 진단하고 Global External ALB 및 Hybrid/Internet NEG 기반 1홉 플랫 직결 L7 제어 평면 상태를 1분 만에 점검 및 처방하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 단일 리전 GPU 재고 부족으로 다중 리전 GKE 및 타 클라우드(EKS, AKS 등) GPU 클러스터를 분산 운영하는 경우
- [ ] 단순 라운드로빈 분배로 특정 클러스터의 VRAM/KV-cache 포화(40% 이상) 시 동적 오버플로가 작동하지 않는 경우
- [ ] 다계층 Istio 메시 중계(허브 -> 중간 프록시 -> 파드)로 인해 TTFT 지연과 크로스 리전 Egress 비용이 증가하는 경우
- [ ] 타 클라우드 GPU 워커 노드의 GKE Fleet vCPU 관리 라이선스 과금을 회피하면서 글로벌 Anycast 1홉 직결을 구성하려는 경우

---

## 2. 빠른 시작 (Quickstart)

```bash
# 1단계: 모의 데이터 가상 실행 (17개 분산 클러스터 시뮬레이션, 과금 및 권한 불필요)
python diagnose.py --dry-run

# 2단계: 대화형 환경 설정 마법사 실행 (선택 사항, .env 자동 생성)
python diagnose.py --config

# 3단계: 환경 변수 및 gcloud 활성 설정 기반 실시간 진단
python diagnose.py
```

**터미널 진단 출력 미리보기:**
```text
종합 진단 결과 : 총 8개 항목 중 PASS: 6건, WARN: 2건, FAIL: 0건
--------------------------------------------------------------------------------
ID       | 분류           | 상태   | 점검 항목 및 실측 증적
--------------------------------------------------------------------------------
CHK-01   | 제어 평면 구조 | [PASS] | 다계층 메시 중계 배제 및 Anycast 1홉 직결 아키텍처
         * 실측 증적 : Global External ALB URL Map(ai-inference-gw) 1홉 플랫 직결 확인
```

세부 CLI 옵션(`--url-map`, `--inference-path`, `--json` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참조한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 서비스 | 필요 역할 (Role) | 용도 |
| :--- | :--- | :--- |
| Compute Engine | `roles/compute.viewer` | 로드 밸런서, URL Map, 백엔드 서비스 및 NEG 조회 |

- 필수 API 활성화: `gcloud services enable compute.googleapis.com container.googleapis.com`
- Cloud Load Balancing 콘솔 ( https://console.cloud.google.com/net-services/loadbalancing )
- GKE 클러스터 콘솔 ( https://console.cloud.google.com/kubernetes )
- GKE Multi-Cluster Inference Gateway 공식 가이드 ( https://docs.cloud.google.com/kubernetes-engine/docs/concepts/about-multi-cluster-inference-gateway )
- 4대 필수 표준 라벨 플래그: `--labels=managed-by=google-cloud-0-to-1,scenario=gke-multi-cluster-inference-gateway,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 종단간 시퀀스, 1홉 직결 설계 원리 및 비기능 규약(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 추적성 매핑, 전체 CLI 옵션, 환경 변수 규격 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 읽기 전용 진단 스크립트로 클라우드 리소스를 생성하거나 변경하지 않으므로 별도의 자원 정리가 필요하지 않다.

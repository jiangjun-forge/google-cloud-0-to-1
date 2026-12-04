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

# Cloud Run Direct VPC Egress 구성 및 네트워크 연결성 진단기

Cloud Run 환경에서 Serverless VPC Access 커넥터의 병목과 인스턴스 비용을 제거하기 위한 Direct VPC Egress 구성 상태, 서브넷 가용 IP 고갈 위험, Private Google Access 및 Cloud NAT 라우팅 정합성을 1분 만에 일괄 진단하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] 기존 Serverless VPC Access 커넥터의 처리량 제약, Cold Start 병목 및 고정 VM 인스턴스 비용을 해소하고 Direct VPC Egress로 전환하고자 한다.
- [ ] Cloud Run 컨테이너 수평 확장 시 서브넷 사설 IP가 고갈되어 인스턴스 기동이 실패할 위험을 사전 점검해야 한다.
- [ ] `all-traffic` 라우팅 설정 후 Cloud NAT 미구성으로 외부 공용 API 통신이 차단되는 장애를 진단해야 한다.
- [ ] 서브넷 Private Google Access(PGA) 미활성화로 Cloud Storage, BigQuery 등 사설 API 호출이 실패하는 원인을 규명하고자 한다.

---

## 2. 빠른 시작 (Quickstart)

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
[2단계] 서브넷 IP 고갈 위험 및 네트워크 라우팅 세부 진단
--------------------------------------------------------------------------------
- 서비스: order-api-prod | 방식: CONNECTOR
  * 진단 결과: [WARNING] 레거시 VPC 커넥터 사용 중 (Direct VPC Egress 전환 권장)
- 서비스: payment-gateway-prod | 방식: DIRECT_VPC | 서브넷: sub-run-prod-01 (10.10.1.0/28)
  * 진단 결과: [CRITICAL] 서브넷 가용 IP 부족 및 Private Google Access 미활성화
- 서비스: analytics-collector-prod | 방식: DIRECT_VPC | 트래픽: all-traffic
  * 진단 결과: [CRITICAL] Cloud NAT 미구성으로 외부 API 통신 실패 위험
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`-r/--region`, `-s/--service` 등) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 진단 실행 최소 IAM 권한

| 서비스 | 필요 역할 (Role) | 최소 IAM 권한 |
| :--- | :--- | :--- |
| `Cloud Run` | `roles/run.viewer` | `run.services.get`, `run.services.list` |
| `Compute Engine` | `roles/compute.networkViewer` | `compute.networks.get`, `compute.routers.get`, `compute.subnetworks.get` |

### 주요 조치 및 관리 콘솔
- **Cloud Run 콘솔**: Direct VPC Egress 네트워킹 전환 및 커넥터 제거 ( https://console.cloud.google.com/run )
- **VPC 네트워크 콘솔**: 서브넷 CIDR 확장 및 Private Google Access 활성화 ( https://console.cloud.google.com/networking/networks/list )
- **Cloud NAT 콘솔**: `all-traffic` 라우팅용 NAT 게이트웨이 구성 ( https://console.cloud.google.com/net-services/nat/list )
- **리소스 생성 4대 필수 라벨**: Cloud Run 서비스 전환 및 테스트 리소스 생성 시 아래 라벨을 필수로 주입한다.
  ```bash
  --labels=managed-by=google-cloud-0-to-1,scenario=cloud-run-direct-vpc-egress-checker,env=sample,created-by=customer-engineer
  ```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스 다이어그램, 설계 원리 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 진단 도구는 읽기 전용으로 메타데이터만 조회하므로 별도의 클라우드 자원을 생성하지 않는다. 실습용 테스트 서비스나 서브넷이 있다면 아래 명령어로 정리한다:

```bash
gcloud run services delete SERVICE_NAME --region=REGION --quiet
gcloud compute networks subnets delete SUBNET_NAME --region=REGION --quiet
```

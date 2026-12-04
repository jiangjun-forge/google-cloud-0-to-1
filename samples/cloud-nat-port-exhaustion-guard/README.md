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

# Cloud NAT 포트 고갈 및 사일런트 패킷 드롭 진단기

GKE 클러스터 및 Compute Engine 환경에서 외부 API 호출 시 발생하는 간헐적 타임아웃 장애의 근본 원인을 규명하기 위해, Cloud NAT의 동적 포트 할당(DPA) 확장 지연과 자원 고갈 패킷 드롭(`OUT_OF_RESOURCES`)을 1분 만에 교차 진단하고 최적의 최소 할당 포트와 커널 재시도 파라미터를 도출하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] GKE 파드 또는 VM에서 외부 결제 PG사, 서드파티 API 호출 시 간헐적으로 `Connection timed out` 또는 `Connection reset by peer`가 발생한다.
- [ ] GCP 콘솔에서 Cloud NAT 상태는 정상으로 표시되나 실트래픽에서 연결 실패가 보고된다.
- [ ] 트래픽 버스트 시 최대 4분(240초) 동안 신규 TCP SYN 패킷이 유실되는 DPA 확장 지연(NET-AV-2)이 의심된다.
- [ ] `minPortsPerVm=64` 기본 설정 상태에서 동시 아웃바운드 연결 수가 병목에 도달했는지 확인해야 한다.

---

## 2. 빠른 시작 (Quickstart)

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
[3] 종합 진단 결과: [CRITICAL]
  * 원인 분석: Cloud NAT 게이트웨이에서 1,420건의 아웃바운드 패킷 드롭(OUT_OF_RESOURCES) 발생
[4] 포트 임계치 초과 인스턴스 상세:
  gke-prod-core-pool-a1b2 | 피크 포트: 1012/1024 (98.8%) | 드롭 수: 860건
[5] 긴급 조치 가이드 및 아키텍처 처방:
  gcloud compute routers nats update nat-gw-prod-main \
    --router=cr-prod-asia-northeast3 --region=asia-northeast3 \
    --enable-dynamic-port-allocation --min-ports-per-vm=256 --max-ports-per-vm=2048
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--router`, `--nat`, `-d/--days` 등) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 진단 실행 최소 IAM 권한

| 서비스 | 필요 역할 (Role) | 최소 IAM 권한 |
| :--- | :--- | :--- |
| `Cloud Monitoring` | `roles/monitoring.viewer` | `monitoring.timeSeries.list` |
| `Compute Engine` | `roles/compute.networkViewer` | `compute.routers.get`, `compute.routers.list` |

### 주요 조치 및 관리 콘솔
- **최소 할당 포트 상향**: `gcloud compute routers nats update`로 `--enable-dynamic-port-allocation --min-ports-per-vm=256 --max-ports-per-vm=2048`을 적용한다.
- **Linux 커널 SYN 재시도 튜닝**: 호스트 노드에서 `net.ipv4.tcp_syn_retries=6`을 `/etc/sysctl.d/99-gcp-nat.conf`에 영구 반영한다.
- **Cloud NAT 콘솔**: 게이트웨이 목록 및 상태 확인 ( https://console.cloud.google.com/net-services/nat/list )
- **리소스 생성 4대 필수 라벨**: 신규 Cloud Router, Cloud NAT 리소스 생성 시 아래 라벨을 필수로 주입한다.
  ```bash
  --labels=managed-by=google-cloud-0-to-1,scenario=cloud-nat-port-exhaustion-guard,env=sample,created-by=customer-engineer
  ```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스 다이어그램, 설계 원리 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 진단 도구는 읽기 전용으로 동작하므로 별도의 클라우드 인프라 자원을 생성하지 않는다. 로컬 임시 설정 파일만 정리한다:

```bash
rm -f .env
```

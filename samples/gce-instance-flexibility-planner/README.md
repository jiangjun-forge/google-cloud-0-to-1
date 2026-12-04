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

# Compute Engine 및 GKE 인스턴스 유연성 및 스톡아웃 방어 설계기

하드웨어 용량 부족(`ZONE_RESOURCE_POOL_EXHAUSTED`) 상황에서 단일 머신 타입 및 단일 존 고착 위험을 진단하고, GKE Custom ComputeClass(CCC)의 능동적 마이그레이션과 Compute Engine Regional MIG의 `instanceSelections` 다중 머신 랭킹 정책을 자동 설계하여 무중단 복원력을 확보하는 진단 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 주요 리전에서 특정 머신 또는 GPU 타입(`g2-standard-8`, `a2-highgpu-8g`, `n2-standard-8`) 프로비저닝 시 `ZONE_RESOURCE_POOL_EXHAUSTED` 에러로 배포나 스케일아웃이 실패한다.
- [ ] GKE 오토스케일러가 노드를 증설하지 못해 파드가 `Pending` 상태로 적체되거나, 스팟 노드 회수 시 대체 노드를 확보하지 못한다.
- [ ] Compute Engine MIG가 단일 인스턴스 템플릿에 고착되어 특정 존 하드웨어 고갈 시 자동 확장에 실패한다.
- [ ] 자원 기반 CUD 약정에 묶여 최신 고성능 머신(N4, C4, C4A Axion)으로 유연하게 이전하지 못하고 있다.

---

## 2. 빠른 시작 (Quickstart)

1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```
```text
[진단 완료] 단일 머신 고착 취약점 스캔 및 5단계 대체 머신 랭킹(N4 -> C4A -> N2D -> N2 -> C3) 산출 완료
* 금액 기반 Flex CUD(Flexible Committed Use Discounts)를 결합하여 유연성과 비용 절감을 동시 달성할 것을 권장한다.
[사내 거버넌스 4대 필수 표준 라벨링]
  --labels=managed-by=google-cloud-0-to-1,scenario=gce-instance-flexibility-planner,env=sample,created-by=customer-engineer
[안내] 복습 및 사내 공유용 진단 리포트가 생성(덮어쓰기)되었다: report.md
```

2) 사내 환경 대화형 설정 (선택 사항)
```bash
python diagnose.py --config
```

3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

기본 실행 모드 외의 세부 CLI 호출 옵션 및 테스트 케이스는 [테스트 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 설명 |
| :--- | :--- |
| `roles/compute.viewer` | Compute Engine 인스턴스 템플릿 및 MIG 설정 조회 권한 |
| `roles/container.viewer` | GKE 클러스터 및 노드 풀 구성 상태 조회 권한 |

- 필수 API 활성화: `gcloud services enable compute.googleapis.com container.googleapis.com`
- Google Cloud Console GKE 클러스터 ( https://console.cloud.google.com/kubernetes/list )
- Google Cloud Console Compute Engine VM 인스턴스 ( https://console.cloud.google.com/compute/instances )
- 지속 사용 할인(CUD) 공식 문서 ( https://cloud.google.com/docs/cuds )
- GKE 노드 풀 및 Compute Engine MIG 생성 시 4대 표준 라벨 필수 적용:
```bash
--labels=managed-by=google-cloud-0-to-1,scenario=gce-instance-flexibility-planner,env=sample,created-by=customer-engineer
```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스, `BR -> FR/NFR` 매핑, 기능 및 비기능 설계, 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 읽기 전용 진단 도구이므로 별도의 클라우드 인프라 자원을 생성하지 않으며, 추가 삭제 절차가 필요하지 않다.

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

# 서울 워크로드 대체 Compute Engine GPU 및 인프라 리전 레이턴시/가용성 프로브 (`gce-region-latency-probe`)

서울 리전(`asia-northeast3`) GPU 및 고성능 인스턴스 재고 부족 시 100ms 미만 지연 시간(RTT)을 충족하는 인접 대안 리전(도쿄, 오사카, 대만, 싱가포르)의 네트워크 레이턴시와 GPU 가용성을 1분 만에 종합 측정하고 최적 배포 리전을 추천하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 서울 리전(`asia-northeast3`)에서 고성능 GPU(A100, H100, G4, L4) 및 최신 머신 타입(C4, N4) 생성 시 `ZONE_RESOURCE_POOL_EXHAUSTED` 에러가 빈번하게 발생한다.
- [ ] 국내 데이터 레지던시 의무 규정은 없으나 실시간 추론 서빙을 위해 서울 기준 100ms 미만 왕복 지연 시간(RTT)을 충족해야 한다.
- [ ] 도쿄, 오사카, 대만, 싱가포르 등 인접 APAC 리전 중 지연 시간이 가장 짧고 목표 GPU를 보유한 대안 비교 데이터가 부족하다.
- [ ] 미국 리전(`us-central1`) 우회 배포 시 발생하는 레이턴시 페널티(140ms 이상)가 서비스 품질(SLA)에 미치는 영향을 사전에 수치로 검증해야 한다.

---

## 2. 빠른 시작 (Quickstart)

1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```
```text
서울 워크로드 대체 Compute Engine GPU 및 인프라 리전 레이턴시 진단 시작 (지연 기준: 100.0 ms, 타깃 GPU: 전체)
리전               위치                    측정 지연(ms)  기준 충족             지원 GPU
asia-northeast1    일본 도쿄 (Tokyo)        34.2 ms       최적 적합 (<60ms)     A100, H100, L4, G4
asia-northeast2    일본 오사카 (Osaka)      38.6 ms       최적 적합 (<60ms)     A100, L4
asia-east1         대만 창화 (Changhua)     46.8 ms       최적 적합 (<60ms)     A100, H100, L4, G4
asia-southeast1    싱가포르 (Singapore)     76.4 ms       허용 범위 (<=100.0ms) A100, H100, L4, G4
us-central1        미국 아이오와 (비교군)   148.5 ms      SLA 초과 (>100.0ms)   A100, H100, L4, G4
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

| 역할 (Role) | 용도 |
| :--- | :--- |
| 필요 없음 | 로컬 TCP 소켓 레이턴시 측정 자체는 무권한으로 실행 |
| `roles/compute.viewer` | (선택) Compute Engine 리전 및 쿼터 조회 (`compute.regions.get`, `compute.regions.list`) |

- 추천 순위: 1순위 도쿄(`asia-northeast1`, ~30-40ms), 2순위 오사카(`asia-northeast2`, ~35-45ms), 3순위 대만(`asia-east1`, ~40-55ms), 4순위 싱가포르(`asia-southeast1`, ~70-90ms).
- Google Cloud Console Compute Engine VM 인스턴스 ( https://console.cloud.google.com/compute/instances )
- Compute Engine 리전 및 GPU 가용성 공식 문서 ( https://cloud.google.com/compute/docs/gpus/gpu-regions-zones )
- 대체 리전 리소스 생성 시 4대 표준 라벨 필수 적용:
```bash
--labels=managed-by=google-cloud-0-to-1,scenario=gce-region-latency-probe,env=sample,created-by=customer-engineer
```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스, `BR -> FR/NFR` 매핑, 기능 및 비기능 설계, 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 네트워크 레이턴시 측정 스크립트로 클라우드 리소스를 생성하지 않는다. 테스트로 배포한 Compute Engine GPU 및 인스턴스는 사용 완료 후 즉시 삭제한다:
```bash
gcloud compute instances delete [INSTANCE_NAME] --zone=[ZONE] --quiet
```

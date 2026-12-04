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

# Cloud Run Compute CUD 약정 할인 최적화 및 권장 엔진 과소 약정 분석

서버리스 Cloud Run 환경에서 자동 스케일링 특성으로 인해 GCP 콘솔 추천 엔진이 초래하는 과소 약정(Under-commitment) 트랩을 분석하고, 3개월 시계열 최저 바닥선(Trough) 기반의 최적 Compute Flexible CUD 약정액과 사전 리소스 최적화 가이드를 처방하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] Cloud Run의 동적 오토스케일링 변동성 때문에 GCP 콘솔 기본 CUD 추천 엔진이 안전 바닥선의 30~50% 수준만 제안하여 절감 기회를 상실한다.
- [ ] 비수기 스케일 인 시 약정 금액 미달로 유휴 비용을 지불할까 우려하여 약정 의사 결정이 지연된다.
- [ ] CPU 상시 할당(Always allocated), 유휴 `min-instances`, 낮은 동시성 등 사전 최적화 없이 불필요한 고정비를 장기 약정할 위험이 있다.

---

## 2. 빠른 시작 (Quickstart)

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
[시간당 사용량 지표 분석 (USD)]
- 평균 시간당 지출     : $52.40 / hour | 피크: $88.60 / hour
- 최저 바닥선(Trough)  : $36.00 / hour (야간/주말 Scale-in 최저점)
[CUD 약정 추천 수치 비교]
1. GCP 콘솔 기본 추천액 : $15.00 / hour (과소 약정 유도)
2. 실질 최적 권장 약정액: $30.60 / hour (바닥선 x 85%, 약정 갭 +$15.60/hr)
[월간 예상 순 절감액 비교 (월 730시간 기준)]
- 콘솔 추천 수용 시    : 1년 약정 $1,861.50 | 3년 약정 $3,066.00
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--lookback-days`, `--safety-margin`, `--billing-account-id`, `--json` 등) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 진단 실행 최소 IAM 권한

| 역할 (Role) | 주요 용도 |
| :--- | :--- |
| `roles/billing.viewer` | Cloud Billing 계정 지출 내역 및 CUD 현황 조회 |
| `roles/run.viewer` | Cloud Run 서비스 구성(`min-instances`, CPU 할당 방식, 동시성) 조회 |
| `roles/monitoring.viewer` | Cloud Monitoring 사용량 시계열 지표 조회 |

### 주요 조치 및 관리 콘솔
- **사전 최적화 선행**: 요청 처리 시에만 CPU 할당(Request-only), 동시성 튜닝, 비운영 환경 `min-instances=0` 적용 후 베이스라인을 확정한다.
- **Compute Flexible CUD 구매**: Google Cloud 콘솔 약정 구매 ( https://console.cloud.google.com/billing/commitments )에서 리포트의 권장 시간당 커밋 금액을 적용한다.
- **Cloud Run 콘솔**: 서비스 구성 확인 ( https://console.cloud.google.com/run )
- **리소스 생성 4대 필수 라벨**: Cloud Run 서비스 배포 시 아래 라벨을 필수로 주입한다.
  ```bash
  --labels=managed-by=google-cloud-0-to-1,scenario=cloud-run-cud-optimizer,env=sample,created-by=customer-engineer
  ```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스 다이어그램, 설계 원리 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 진단 및 계산 도구이므로 추가 클라우드 리소스를 프로비저닝하지 않는다. 실제 구매한 CUD 약정은 구매 후 취소가 불가능하므로 반드시 90일 이상의 트래픽 시계열과 안전 마진을 검증한 뒤 구매를 확정한다.

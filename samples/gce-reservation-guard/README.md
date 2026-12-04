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

# Compute Engine 하드웨어 예약(Reservation) 및 CUD 용량 보장 통합 진단기

Compute Engine 특정 리전 및 존에서 발생하는 용량 고갈(`ZONE_RESOURCE_POOL_EXHAUSTED`) 사태를 감사 로그로 역추적하고, 물리적 용량 확보가 없는 무방비 약정(Unreserved CUD) 위험과 GPU/특수 머신의 Future Reservation(FR) 미제출 및 승인 지연 문제를 한 번에 진단하는 통합 인프라 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 주요 리전에서 N4, N2 또는 GPU 머신 프로비저닝 시 `ZONE_RESOURCE_POOL_EXHAUSTED` 에러로 인스턴스 생성이 중단된다.
- [ ] 1년 또는 3년 CUD 약정을 체결했으나 물리적 하드웨어 예약이 결합되지 않아 요금은 지출되면서 인스턴스를 띄우지 못하는 손실이 발생한다.
- [ ] GPU(H100, A100, L4) 프로젝트를 위해 Future Reservation을 생성했으나 제출(Submit)을 누락하여 `DRAFTING` 상태로 방치되어 있다.
- [ ] Future Reservation 최소 리드 타임(120시간 / 5일)을 지키지 못해 용량 심사 거절이나 서비스 론칭 지연 위험이 있다.

---

## 2. 빠른 시작 (Quickstart)

1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```
```text
[진단 완료] 스톡아웃 감사 로그 역추적, CUD 대 온디맨드 예약 커버리지, Future Reservation(DRAFTING) 점검 완료
GKE ComputeClass(CCC) 및 MIG instanceSelections 다중 머신 유연성을 동시 적용할 것을 권장한다.
[사내 거버넌스 4대 필수 표준 라벨]
  managed-by=google-cloud-0-to-1, scenario=gce-reservation-guard, env=sample, created-by=customer-engineer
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
| `roles/compute.viewer` | CUD 약정 및 온디맨드/Future Reservation 목록 조회 권한 |
| `roles/logging.viewer` | Cloud Logging 스톡아웃 감사 로그 조회 권한 |

- 필수 API 활성화: `gcloud services enable compute.googleapis.com logging.googleapis.com`
- Google Cloud Console Compute Engine Reservations ( https://console.cloud.google.com/compute/reservations )
- Compute Engine Reservations 공식 문서 ( https://cloud.google.com/compute/docs/instances/reservations-overview )
- Future Reservations 공식 문서 ( https://cloud.google.com/compute/docs/instances/future-reservations-overview )
- 온디맨드 예약 선점 시 4대 표준 라벨 필수 적용:
```bash
--labels=managed-by=google-cloud-0-to-1,scenario=gce-reservation-guard,env=sample,created-by=customer-engineer
```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스, `BR -> FR/NFR` 매핑, 기능 및 비기능 설계, 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 읽기 전용 진단 도구이므로 별도의 클라우드 인프라 자원을 생성하지 않는다. 진단 후 테스트로 생성한 온디맨드 Reservation은 검증 완료 후 즉시 삭제한다:
```bash
gcloud compute reservations delete res-guaranteed-capacity --zone=[ZONE] --quiet
```

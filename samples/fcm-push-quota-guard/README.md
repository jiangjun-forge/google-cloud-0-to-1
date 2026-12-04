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

# FCM 대량 푸시 쿼터 고갈 방어 및 429 쓰로틀링 복원력 진단

모바일 앱 대규모 마케팅이나 긴급 공지 발송 시 Firebase Cloud Messaging(FCM) HTTP v1 API의 다운스트림 메시지 할당량 초과로 발생하는 429 Quota Exceeded 쓰로틀링과 메시지 유실을 진단하고, 사전 쿼터 증설 및 토큰 버킷 속도 제한, Full Jitter 지수 백오프 복원력 패턴을 처방한다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] **FCM API 429 할당량 초과**: FCM HTTP v1 API 프로젝트당 분당 다운스트림 메시지 기본 전송 한도(600,000건/분) 초과로 `429 RESOURCE_EXHAUSTED` 에러와 푸시 전송 실패가 발생한다.
- [ ] **재시도 폭풍과 지연 누적**: 실패 요청에 고정 지연 또는 무제한 재시도를 수행하여 쓰로틀링이 가중되고 긴급 알림 전달이 지연된다.
- [ ] **기기 토큰 팬아웃 병목**: 개별 기기 토큰에 대한 단건 API 루프 호출로 백엔드 연결 고갈 및 네트워크 지연이 누적된다.

---

## 2. 빠른 시작 (Quickstart)

1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```
```text
종합 진단 상태 : ACTION_REQUIRED
1. [CRITICAL] DOWNSTREAM_QUOTA_EXCEEDED: 피크 발송량(750,000건/분)이 할당량(600,000건/분)을 125.0% 초과
2. [WARNING] TOKEN_BUCKET_RATE_LIMITING: 발송 백엔드 토큰 버킷 속도 제한기 누락
3. [WARNING] EXPONENTIAL_BACKOFF_AND_JITTER: Full Jitter 기반 지수 백오프 미적용
4. [INFO] TOPIC_FANOUT_OPTIMIZATION: 브로드캐스트 발송 시 토픽 팬아웃 전환 권장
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
| `roles/serviceusage.serviceUsageViewer` | FCM API 할당량 및 제한 수치 조회 |
| `roles/monitoring.viewer` | Cloud Monitoring 다운스트림 전송량 및 429 에러율 조회 |
| `roles/serviceusage.quotaAdmin` | (선택) Google Cloud Console에서 할당량 상향 요청 승인 |

- Google Cloud Console 할당량 및 시스템 한도 ( https://console.cloud.google.com/iam-admin/quotas )
- Firebase Console ( https://console.firebase.google.com )
- FCM 쓰로틀링 및 할당량 공식 가이드 ( https://firebase.google.com/docs/cloud-messaging/throttling-and-quotas )
- 연계 백엔드(`Cloud Run`, `GKE`, `Compute Engine`) 리소스 생성 시 4대 표준 라벨 필수 적용:
```bash
--labels=managed-by=google-cloud-0-to-1,scenario=fcm-push-quota-guard,env=sample,created-by=customer-engineer
```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스, `BR -> FR/NFR` 매핑, 기능 및 비기능 설계, 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 진단 도구이므로 별도의 클라우드 인프라 자원을 생성하지 않는다. 상향된 FCM 할당량은 별도 비용이 발생하지 않으며, 이벤트 종료 후 필요 시 Google Cloud Console에서 기본값으로 하향 조정할 수 있다.

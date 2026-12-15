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

# Cloud Run TUI 운영, 카나리 가드 및 Advisor 진단 리포트 (`cloud-run-tui-ops`)

- **실행 모드**: `dry-run`
- **대상 프로젝트**: `sample-project-id`
- **기본 리전**: `asia-northeast3`
- **생성 시각**: `2026-12-15 05:07:42 UTC`
- **원작자 및 MIT 원본 저장소**: ChiYoung Choi (`gcrun`, https://github.com/zitrocy/gcrun )

---

## 1. 로컬 `gcrun` TUI/CLI 환경 점검

- **설치 여부**: `설치됨`
- **바이너리 경로**: `/usr/local/bin/gcrun`
- **버전**: `gcrun v0.x (dry-run simulation)`

---

## 2. Cloud Run 서비스 플릿 및 Advisor 진단 요약

| 서비스 | 리전 | Ready | 최신 트래픽(%) | 5xx 오류율(%) | p95(ms) | 상태 | 진단 소견 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `orders-api` | `asia-northeast3` | `True` | 90 | 0.4 | 142 | **WARN** | min-instances=0 설정으로 콜드 스타트 지연 위험 존재 |
| `checkout-worker` | `asia-northeast3` | `True` | 100 | 2.8 | 480 | **FAIL** | 5xx 오류율(2.8%)이 카나리 롤백 임계치(2.0%) 초과 |
| `catalog-gateway` | `asia-northeast3` | `True` | 100 | 0.1 | 85 | **PASS** | 정상 (CPU 상시 할당 및 헬스 체크 정합) |

---

## 3. 가드형 카나리(`canary`) 및 실시간 감시(`watch`) 처방

- **카나리 대상 서비스**: `orders-api`
- **트래픽 단계**: `10 -> 30 -> 100%`
- **자동 롤백 기준**: 각 단계에서 5xx > 2.0% 또는 Ready 상태 하락 시 직전 안정 리비전 100% 자동 복구
- **권장 시뮬레이션 명령**: `gcrun canary -p sample-project-id -s orders-api --steps 10,30,100 --max-error-rate 2.0 --dry-run`

| 감시 서비스 | 지표 | 관측값(%) | 임계치(%) | 경보 발생 |
| :--- | :--- | :---: | :---: | :---: |
| `orders-api` | `5xx_error_rate` | 0.4 | 2.0 | `OK` |
| `checkout-worker` | `5xx_error_rate` | 2.8 | 2.0 | `TRIGGERED` |
| `catalog-gateway` | `5xx_error_rate` | 0.1 | 2.0 | `OK` |

---

## 4. 표준 CLI 실행 및 4대 라벨 거버넌스 명령

```bash
gcrun -p sample-project-id
gcrun advisor -p sample-project-id --all --export md -o advisor-report.md
gcrun canary -p sample-project-id -s orders-api --steps 10,30,100 --max-error-rate 2.0 --dry-run
gcrun watch -p sample-project-id -s orders-api --once --json --fail-on-alert
gcloud run services update orders-api --region=asia-northeast3 --project=sample-project-id --min-instances=1 --labels=managed-by=google-cloud-0-to-1,scenario=cloud-run-tui-ops,env=sample,created-by=customer-engineer
```

---

## 5. 참조 레퍼런스

- 원작자 MIT 오픈소스 (`gcrun`): https://github.com/zitrocy/gcrun
- 한국어 공식 가이드: https://github.com/zitrocy/gcrun/blob/main/README.ko.md
- 선택 애드온 (`gcrun Pro` Chrome 사이드패널, 별도 비공개 제품): https://zitrocy.github.io/gcrun-releases/

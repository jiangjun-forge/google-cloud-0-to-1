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

# Cloud Run 다수 서비스 TUI 운영 및 카나리 롤백 가드 (`cloud-run-tui-ops`)

다수의 Cloud Run 서비스를 운영 및 이전하는 환경에서 콘솔 탭 전환 피로와 로그 추적 지연을 해소하고, k9s 스타일 오픈소스 TUI 도구인 `gcrun` 기반의 Advisor 점검, 가드형 카나리 롤백 및 실시간 임계치 감시를 단일 진단 파이프라인으로 통합 검증하는 샘플이다. 본 샘플은 원작자 `ChiYoung Choi`가 MIT 라이선스로 공개한 `gcrun` 저장소 ( https://github.com/zitrocy/gcrun ) 및 한국어 가이드 ( https://github.com/zitrocy/gcrun/blob/main/README.ko.md )를 정식 레퍼런스로 연결하여 구성했다. (As of 2026-12-15)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- 다수의 Cloud Run 서비스와 리비전, 트래픽 분할 및 환경 변수를 확인하기 위해 Google Cloud 콘솔 탭을 반복 전환하며 운영 병목이 발생한다.
- 카나리 트래픽 전환 중 5xx 오류율 및 p95 지연 시간 급증을 즉시 포착하지 못해 직전 안정 리비전으로의 롤백이 지연된다.
- 실시간 로그 테일링, 심각도 필터링 및 검색 하이라이팅을 터미널에서 즉시 수행할 표준 TUI 도구가 부재하다.
- `min-instances=0` 콜드 스타트 위험이나 인스턴스 급증, Ready 상태 하락을 서비스 단위로 일괄 점검하고 감사 리포트로 남길 기준이 필요하다.

---

## 2. 빠른 시작 (Quickstart)

```bash
# 1단계: GCP 권한 및 gcrun 설치 없이 모의 Cloud Run 플릿으로 1초 가상 실행
python diagnose.py --dry-run

# 2단계: (선택 사항) 대화형 마법사로 활성 gcloud 설정 감지 및 .env 생성
python diagnose.py --config

# 3단계: 환경 변수 및 gcloud 활성 설정 기반 실시간 진단 실행
python diagnose.py
```

```text
========================================================================
Cloud Run TUI 운영 및 카나리 가드 진단 결과 (cloud-run-tui-ops)
========================================================================
- 실행 모드: dry-run | 프로젝트: sample-project-id | 리전: asia-northeast3
- gcrun 바이너리: 설치됨 (gcrun v0.x (dry-run simulation))
- 점검 서비스 수: 3개 | 카나리 단계: 10 -> 30 -> 100%
- 원작자 MIT 원본: ChiYoung Choi ( https://github.com/zitrocy/gcrun )
[완료] 상세 리포트 저장됨: .../samples/cloud-run-tui-ops/report.md
```

> 기본 옵션 외 세부 CLI 호출 옵션(`--region`, `--service`, `--mode`, `--steps`, `--max-error-rate`, `--json`)과 테스트 케이스 명세는 [테스트 설계서 (TDD)](docs/TDD.md)에서 확인한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 최소 IAM 역할 | 용도 | 비고 |
| :--- | :--- | :--- |
| `roles/run.viewer` | Cloud Run 서비스, 리비전, 트래픽 분할 조회 | 읽기 전용 진단 및 TUI 탐색 |
| `roles/logging.viewer` | 실시간 로그 테일링 및 오류 로그 검색 | `gcrun` 로그 뷰어 연동 |
| `roles/monitoring.viewer` | 5xx 오류율, p95 지연 및 인스턴스 지표 조회 | `gcrun watch` 및 `canary` 판정 |
| `roles/run.developer` | 카나리 트래픽 변경 및 안정 리비전 롤백 | 트래픽 변경 실행 시에만 선택 부여 |
| `roles/iap.tunnelResourceAccessor` | VPC 배스천 인스턴스 IAP SSH 터널 접속 | 선택 사항 (IAP 방화벽 `35.235.240.0/20:22` 필요) |

- **Google Cloud 콘솔**: Cloud Run 서비스 목록 및 리비전 트래픽 ( https://console.cloud.google.com/run )
- **오픈소스 원본 및 설치**: `brew install zitrocy/tap/gcrun` 또는 GitHub Releases ( https://github.com/zitrocy/gcrun )
- **선택 애드온 안내**: Google Cloud 콘솔 옆에서 로컬 브리지(`gcrun serve`)로 동작하는 Chrome 사이드패널(`gcrun Pro`)은 별도 비공개 제품이다 ( https://zitrocy.github.io/gcrun-releases/ ).
- **4대 필수 리소스 라벨 규약**: Cloud Run 서비스 생성 및 업데이트 명령에는 다음 4대 표준 라벨을 필수로 포함한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=cloud-run-tui-ops,env=sample,created-by=customer-engineer`).

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md)
- [시스템 설계서 (SDD)](docs/SDD.md)
- [테스트 설계서 (TDD)](docs/TDD.md)

---

## 5. 리소스 정리 (Teardown) 안내

본 진단기는 읽기 전용 조회를 기본으로 수행하며 별도 클라우드 리소스를 자동 생성하지 않는다. 실습 과정에서 생성한 로컬 설정(`.env`), 진단 리포트(`report.md`) 또는 테스트용 Cloud Run 서비스가 있다면 사용자 검증 완료 후 직접 수동으로 정리한다:

```bash
# 로컬 gcrun 바이너리 제거 예시 (Homebrew 설치 시)
brew uninstall gcrun

# 테스트용 Cloud Run 서비스 수동 삭제 예시
gcloud run services delete <SERVICE_NAME> --region=asia-northeast3 --project=<PROJECT_ID>
```

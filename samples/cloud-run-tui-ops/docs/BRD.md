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

# 비즈니스 요구 사항 명세서 (BRD): Cloud Run 다수 서비스 TUI 운영 및 카나리 롤백 가드

본 문서는 다수의 Cloud Run 서비스를 운영하는 환경에서 콘솔 탭 전환 피로, 카나리 배포 롤백 지연, 실시간 로그 추적 병목 및 설정 편차 문제를 해결하기 위한 `cloud-run-tui-ops`의 비즈니스 요구 사항(`BR-01`~`BR-06`)을 정의한다. (원작자 `ChiYoung Choi` MIT 오픈소스 `gcrun`: https://github.com/zitrocy/gcrun )

---

## 1. 비즈니스 배경 및 문제점 (Pain Points)

- **다수 서비스 콘솔 탐색 병목**: 수십 개의 Cloud Run 서비스를 운영 및 이전할 때 서비스, 리비전, 트래픽 분할, 환경 변수, YAML을 확인하기 위해 Google Cloud 콘솔 탭을 반복 전환해야 한다.
- **카나리 배포 롤백 지연**: 신규 리비전 트래픽 점진 전환 중 5xx 오류율 또는 p95 지연 급증을 즉시 검증하지 못하면 직전 안정 리비전으로의 복구가 늦어진다.
- **터미널 기반 통합 관제 부재**: 기존 `gcloud` 인증을 재사용해 실시간 로그 테일링, 심각도 필터링 및 Advisor 진단을 한 화면에서 수행하는 경량 TUI 워크플로가 필요하다.

---

## 2. 대상 사용자 (Target Audience)

- **SRE 및 플랫폼 엔지니어**: 다수의 Cloud Run 서비스 상태를 터미널에서 신속하게 점검하고 카나리 배포 안전성을 검증하는 실무자.
- **애플리케이션 운영 담당자**: 실시간 로그 테일링과 5xx/인스턴스 이상 경보를 자동화하고 표준 감사 리포트를 생성하는 담당자.

---

## 3. 비즈니스 요구 사항 (`BR-01`~`BR-06`, 1 BR = 1 Atomic Concern)

- **BR-01 (계층형 환경 설정 및 `gcrun` 바이너리 탐지)**: CLI 인자, `.env`, `gcloud config` 순으로 대상 프로젝트와 기본 리전(`asia-northeast3`)을 확정하고, 로컬 `gcrun` 바이너리 설치 여부 및 버전을 자동 판별한다.
- **BR-02 (Cloud Run 서비스 플릿 및 Advisor 일괄 점검)**: 대상 프로젝트 내 Cloud Run 서비스들의 Ready 상태, 리비전 트래픽 분할, `min-instances` 구성, 5xx 오류율 및 p95 지연을 수집해 위험 등급을 판정한다.
- **BR-03 (가드형 카나리 단계 및 자동 롤백 계획 수립)**: 트래픽 단계(`--steps`)와 오류율 허용 임계치(`--max-error-rate`)를 기반으로 카나리 실행 명령과 직전 안정 리비전 자동 롤백 조건을 산출한다.
- **BR-04 (5xx 및 인스턴스 임계치 경보 평가)**: 서비스별 5xx 오류율 관측치를 허용 임계치와 대조해 `watch` 경보 발생 여부를 판정하고 Webhook 연동 가이드를 제공한다.
- **BR-05 (무권한 가상 실행 및 구조화 리포트 생성)**: 외부 클라우드 호출 없이 모의 플릿 데이터로 종단간 시뮬레이션을 수행하고, 원작자 레퍼런스를 포함한 `report.md` 및 `--json` 출력을 생성한다.
- **BR-06 (4대 표준 리소스 라벨 거버넌스 준수)**: 처방되는 모든 `gcloud run` 변경 명령에 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입한다.

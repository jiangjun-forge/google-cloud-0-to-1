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

# 비즈니스 요구 사항 명세서 (BRD): lro-polling-quota-guard

## 1. 프로젝트 개요 및 비즈니스 배경
Google Cloud 비동기 장기 실행 작업(LRO, Long-Running Operations) 파이프라인(Speech-to-Text, Document AI, Video Intelligence, Translation 등)에서 대시보드상 요청 RPM이 정상 한도 내에 있음에도 발생하는 원인 불명의 `429 RESOURCE_EXHAUSTED` 장애를 진단하고, Python SDK(`google-api-core`) 비동기 폴링 지수 백오프 최적화 및 비동기 분리 아키텍처를 처방하는 범용 진단 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 개발자가 수동 콘솔 점검에 의존할 경우 메트릭 착시 현상으로 인해 장애 원인을 파악하지 못하고 배치 파이프라인이 장시간 마비될 수 있다. 본 미니 프로젝트(`lro-polling-quota-guard`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 비즈니스 요구 사항 목록

### BR-01: 다중 LRO 서비스 백그라운드 폴링 트래픽 모델링
- Speech-to-Text, Document AI, Video Intelligence, Translation 등 사내 주요 비동기 워크로드의 동시 작업 수(Concurrency)에 따라 발생하는 백그라운드 `GetOperation` 호출량을 시뮬레이션하고, 서비스별 `operation_requests` 쿼터 소진 위험도를 산출해야 한다.

### BR-02: 대시보드 지표 착시 현상 규명 및 RCA 브리핑
- 주 작업 요청 지표(예: `batch_recognize_requests`, `batch_process_requests`)와 숨겨진 `operation_requests` 지표의 분리 구조를 명확히 제시하고, 메트릭 불일치로 인한 장애 원인을 비개발자 및 관리자도 이해할 수 있도록 명료하게 분석 보고해야 한다.

### BR-03: 클라이언트 SDK 코드 레벨 즉각 조치 처방 제공
- 별도의 인프라 증설 없이 즉시 적용 가능한 Python SDK 지수 백오프 커스텀 폴링 코드 스니펫을 터미널과 가이드에 서비스별로 즉시 제시해야 한다.

### BR-04: 엔터프라이즈 비동기 큐 분리 아키텍처 가이드 및 표준 리포트 생성
- 워커 프로세스의 동기식 블로킹 대기를 제거하고 Cloud Tasks/Pub/Sub 기반의 작업 상태 일괄 수집 패턴으로 전환하는 중장기 아키텍처 표준과 복습용 마크다운 리포트(`report.md`)를 자동 생성해야 한다.

### BR-05: 사내 거버넌스 4대 필수 라벨링 준수
- 비동기 LRO 파이프라인 연계 리소스(Cloud Storage, Cloud Tasks, Pub/Sub 등) 프로비저닝 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다.

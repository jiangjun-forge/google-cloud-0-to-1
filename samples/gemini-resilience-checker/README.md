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

# Gemini API 복원력 패턴 자가 진단 (`gemini-resilience-checker`)

Gemini API 호출 소스 코드에서 429 과부하 에러와 일시적 네트워크 장애를 방어하기 위한 지수 백오프, 지터(무작위 대기), 최대 재시도 제약, 폴백 모델 체인 구비 여부를 1분 만에 정적 진단하고 표준 처방 코드를 제시하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 트래픽 집중 시 간헐적 `429 Resource Exhausted` 또는 `503` 오류로 서비스가 중단되는 경우
- [ ] 지터(Jitter) 없는 고정 간격 재시도로 인해 폭풍 재시도(Thundering Herd) 부하가 발생하는 경우
- [ ] 최대 재시도 횟수 제한(Max Retries)이 누락되어 무한 대기나 과다 호출 비용 누수가 발생하는 경우
- [ ] 주력 모델 장애 또는 쿼터 소진 시 대체 모델로 우회하는 폴백 모델 체인이 누락된 경우

---

## 2. 빠른 시작 (Quickstart)

```bash
# 1단계: 모의 데이터 가상 실행 (GCP 과금 및 권한 불필요)
python diagnose.py --dry-run

# 2단계: 대화형 환경 설정 마법사 실행 (선택 사항, .env 자동 생성)
python diagnose.py --config

# 3단계: 환경 변수 및 현재 디렉터리 기준 소스 코드 정적 진단
python diagnose.py
```

**터미널 진단 출력 미리보기:**
```text
[데모 실행] --dry-run 모드가 활성화되어 가상 분석 결과를 시뮬레이션한다.
========================================================================
[진단 결과] Gemini API 호출 복원력(Resilience) 진단 리포트
========================================================================
진단된 API 호출 소스 파일: 2건
[파일: app/services/llm_client.py]
  - 지수 백오프 및 재시도: [경고] 누락
  - 지터 무작위 대기 제어: [경고] 누락
  - 최대 재시도 횟수 제한: [경고] 누락
  - 폴백 모델 예외 체인  : [권장] 미적용
```

세부 CLI 옵션(`--path`, `--project` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참조한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 권한 항목 | 요구 조건 | 비고 |
| :--- | :--- | :--- |
| GCP IAM 권한 | 필요 없음 | 순수 로컬 또는 Cloud Shell 환경 정적 진단 도구 |
| 로컬 환경 권한 | 소스 코드 읽기 권한 | 스캔 대상 프로젝트 디렉터리 접근 권한 |

- Service Health 콘솔 ( https://console.cloud.google.com/servicehealth )
- Vertex AI 콘솔 ( https://console.cloud.google.com/vertex-ai )
- 클라우드 인시던트 핸들링 모범 사례 가이드 ( https://cloud.google.com/blog/topics/developers-practitioners/cloud-reliability-incident-handling-best-practices )
- 4대 필수 표준 라벨 플래그: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-resilience-checker,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 종단간 시퀀스, 보안 경계 및 비기능 규약(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 추적성 매핑, 전체 CLI 옵션, 환경 변수 규격 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 소스 코드 정적 분석기이므로 클라우드 상에 생성된 리소스가 없으며, 별도의 자원 정리 작업이 필요하지 않다.

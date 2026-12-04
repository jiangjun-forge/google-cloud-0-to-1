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

# Google Cloud Well-Architected Framework(WAF) 명세 린터 (`gcp-waf-linter`)

AI 에이전트 기반 Spec-Driven Development 환경에서 작성된 프로젝트의 모든 마크다운(`*.md`) 명세 문서를 대상으로 Google Cloud Well-Architected Framework(WAF) 7대 아키텍처 차원, 명세 내부 논리 모순 교차 검증 및 가독성/모호어까지 25개 항목 100점 만점 루브릭으로 자동 채점하는 정적 린터다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] AI 코딩 에이전트가 생성한 설계 문서에서 요구 사항 ID(`BR-*`, `REQ-*`, `FR-*`, `NFR-*`) 교차 참조나 원시 자료 모순 해소가 누락되는 경우가 있다.
- [ ] 원문에 없는 SLA 지연 시간, 비용, 동시성 수치를 모델이 단정적으로 기입(환각)하는지 구현 착수 전에 걸러내고 싶다.
- [ ] 읽기 전용 에이전트 권한 분리, 고위험 작업 HITL 승인 게이트, 양방향 PII 마스킹, WORM 감사 로그, 4대 표준 라벨링 등 실전 항목 누락을 자동 감사하고자 한다.

---

## 2. 빠른 시작 (Quickstart)

1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```
```text
Google Cloud Well-Architected Framework(WAF) 명세 린터 결과
- 참고 프로젝트: sample-project-id
- 평가 대상: 내장 모의 명세 표본 (sample-corp)
- 종합 점수: 92 / 100점 (PASS 22건, WARN 2건, FAIL 1건)
[완료] 상세 평가 리포트가 저장되었다: report.md
```

2) 사내 환경 대화형 설정 (선택 사항)
```bash
python diagnose.py --config
```

3) 로컬 명세 경로(하위 모든 `*.md`) 대상 정적 평가 실행
```bash
python diagnose.py
```

기본 실행 모드 외의 세부 CLI 호출 옵션 및 테스트 케이스는 [테스트 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 구분 | 필요 권한 | 비고 |
| :--- | :--- | :--- |
| `GCP IAM` | 필요 없음 | Python 3 표준 라이브러리만으로 로컬 `*.md` 정적 감사 |

- Google Cloud Architecture Framework ( https://cloud.google.com/architecture/framework )
- Google Cloud Security Best Practices ( https://cloud.google.com/security/best-practices )
- 설계서 내 GCP 리소스 택소노미 작성 시 4대 표준 라벨 필수 적용:
```bash
--labels=managed-by=google-cloud-0-to-1,scenario=gcp-waf-linter,env=sample,created-by=customer-engineer
```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스, `BR -> FR/NFR` 매핑, 기능 및 비기능 설계, 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 평가기는 클라우드 인프라를 프로비저닝하지 않으므로 별도의 클라우드 리소스 정리가 필요 없다. 로컬에서 생성된 `.env` 파일이나 임시 평가 리포트(`report.md`)만 필요에 따라 정리한다.

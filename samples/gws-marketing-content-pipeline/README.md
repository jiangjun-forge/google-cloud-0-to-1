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

# Google Workspace 마케팅 콘텐츠 파이프라인 (`gws-marketing-content-pipeline`)

서버 인프라 구축이나 로컬 개발 환경 설정 없이 Google AI Studio API Key 1회 등록만으로 Google Drive와 Google Sheets 환경에서 마케팅 캠페인 기획, 멀티 채널 콘텐츠 생성 및 AI 페르소나 다면 평가를 실행하는 워크스페이스 자동화 파이프라인이다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 클라우드 인프라 승인이나 로컬 개발 도구 설치 없이 Google Drive와 Google Sheets 안에서 생성형 AI 마케팅 파이프라인을 구축하려는 경우
- [ ] 아이디어 메모 한 줄로 캠페인 기획서(PLAN)와 채널별 제작 명세서(SPEC)를 자동 도출하려는 경우
- [ ] 타깃 AI 페르소나 패널 합성 및 멀티 채널 콘텐츠(카피, 3종 이미지, 9:16 숏폼 영상) 초판(`rv-00`)을 일괄 생성하려는 경우
- [ ] 가상 소비자 패널 다면 평가와 마케터 보정 지침 기반 무제한 개정 루프(`rv-01`~`rv-99`)를 운영하려는 경우

---

## 2. 빠른 시작 (Quickstart)

```bash
# 1단계: 로컬 가상 E2E 시나리오 및 에지 케이스 검증 (API 키 불필요)
python3 test_pipeline.py --dry-run

# 2단계: 9대 Apps Script 모듈 단일 번들 빌드 및 구문 검증 (개발자용)
python3 build_bundle.py

# 3단계: Google Sheets 배포 (확장 프로그램 > Apps Script에 bootstrap.js, appsscript.json 등록 후 사이드바에서 API Key 저장)
```

**파이프라인 실행 현황 미리보기:**
```text
[Campaign Pipeline State]
- Workspace Directory : My Drive/Marketing Campaigns/2026-Q4-Launch
- Phase 1 (PLAN)      : [COMPLETED] 캠페인 기획서 생성 (cymbal-q4-plan.gdoc)
- Phase 2 (SPEC)      : [COMPLETED] 채널별 제작 명세서 도출 (social, mobile, email)
- Phase 3 (Content)   : [COMPLETED] 초판(rv-00) 카피라이팅 및 숏폼 비디오 생성
- Phase 4 (Feedback)  : [IN_PROGRESS] 가상 소비자 페르소나 패널 다면 평가 진행 중
```

로컬 테스트 러너 세부 CLI 옵션(`--all`, `--scenario`, `--edge`, `--gas`, `--live`, `--api-key`) 및 Apps Script 진입점 명세는 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참조한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 권한 항목 | 요구 조건 | 용도 |
| :--- | :--- | :--- |
| GCP IAM 권한 | 필요 없음 (Zero-GCP) | Google AI Studio API Key 기반 직접 호출 |
| Google Workspace OAuth | Drive, Docs, Sheets, Forms 접근 승인 | 캠페인 폴더, 문서, 설문 폼 및 사이드바 제어 |

- Google Drive 콘솔 ( https://drive.google.com )
- Google AI Studio API Key 발급 콘솔 ( https://aistudio.google.com/app/apikey )
- 4대 필수 표준 라벨 플래그(연관 GCP 확장 연동 시): `--labels=managed-by=google-cloud-0-to-1,scenario=gws-marketing-content-pipeline,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 종단간 시퀀스, 보안 경계 및 비기능 규약(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 추적성 매핑, `build_bundle.py`/`test_pipeline.py` CLI 옵션 및 기능 구현 명세(`FR-01`~`FR-27`)

---

## 5. 리소스 정리 (Teardown) 안내

본 솔루션은 상시 가상 머신이나 전용 데이터베이스를 생성하지 않는다. 실습 종료 후 Google Drive에서 해당 캠페인 폴더 1개만 휴지통으로 이동하여 비우면 모든 산출물이 정리된다. (브라우저 6분 타임아웃 및 30MB 페이로드 제약상 15~30초 숏폼 영상을 권장하며, 대용량 장문 영상은 Vertex AI 및 Cloud Run 이관을 권장한다.)

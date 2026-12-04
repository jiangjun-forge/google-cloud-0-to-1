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

# Vertex AI Search 데이터 저장소 색인 및 그라운딩 정합성 진단기 (vertex-search-grounding-validator)

Agent Platform 및 RAG 파이프라인에서 Cloud Storage 원본 문서와 Vertex AI Search(Discovery Engine) 데이터 저장소 간의 색인 누락, 청킹 및 파서 설정 오류, 서비스 에이전트 권한 누락 및 Gemini 그라운딩 검색 품질 저하를 일괄 진단하고 처방하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] Cloud Storage 버킷에 신규 문서나 개정 규정을 업로드했으나 Vertex AI Search 및 Gemini 답변에 최신 내용이 반영되지 않을 때
- [ ] 원본 스토리지 객체 수 대비 데이터 저장소에 색인 완료된 문서 수가 부족해 색인 누락률을 전수 파악해야 할 때
- [ ] 복잡한 표(Table), 다단 레이아웃, 스캔 PDF가 단순 Digital Parser로 처리되어 검색 품질이 저하될 때
- [ ] Discovery Engine 서비스 에이전트(`gcp-sa-discoveryengine`)의 스토리지 읽기 권한(`roles/storage.objectViewer`) 누락 및 그라운딩 신뢰도 점수를 점검해야 할 때

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

```text
저장소 ID                     원본 문서 수      색인 문서 수      동기화율       상태
--------------------------------------------------------------------------------
enterprise-knowledge-ds    2400         1850         77.1%      WARNING
customer-faq-ds            500          500          100.0%     OK
--------------------------------------------------------------------------------
* 진단 결과: [WARNING] GCS 원본 대비 550건(22.9%) 색인 누락 및 스캔 PDF 파싱 불가
* 그라운딩 신뢰도 점수: enterprise-knowledge-ds 0.62 / customer-faq-ds 0.95
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

상세 CLI 옵션(`--project`, `--location`, `--datastore`, `--bucket`, `--query`) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 최소 IAM 권한

| 역할 (Role) | 최소 IAM 권한 |
| :--- | :--- |
| `Discovery Engine 뷰어(roles/discoveryengine.viewer)` | `discoveryengine.dataStores.get`, `discoveryengine.documents.list` |
| `스토리지 객체 뷰어(roles/storage.objectViewer)` | `storage.buckets.get`, `storage.objects.get`, `storage.objects.list` |

### 핵심 조치 및 참조 링크
- Vertex AI Search 데이터 저장소 콘솔 ( https://console.cloud.google.com/vertex-ai/data-stores )
- 비정형 데이터 저장소 생성 및 관리 ( https://cloud.google.com/generative-ai-app-builder/docs/create-data-store-es )
- 문서 파싱 및 청킹 가이드 ( https://cloud.google.com/generative-ai-app-builder/docs/parse-chunk-documents )
- Vertex AI Search 기반 Gemini 그라운딩 ( https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal/ground-gemini )
- 복합 PDF 문서는 Layout Parser(200~500 토큰 청킹)로 전환하고, 연계 리소스 생성 시 4대 표준 라벨을 필수로 적용한다:
  `--labels=managed-by=google-cloud-0-to-1,scenario=vertex-search-grounding-validator,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~) 명세
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, RAG 보안 경계 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 상세 옵션, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 진단 도구는 읽기 전용으로 메타데이터와 색인 상태를 조회하므로 별도의 클라우드 인프라 자원을 생성하지 않는다. 테스트용 데이터 저장소는 데이터 저장소 콘솔 ( https://console.cloud.google.com/vertex-ai/data-stores ) 에서 삭제한다.

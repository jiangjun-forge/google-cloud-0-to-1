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

# 온프레미스 대용량 영상 STS 보안 전송 파이프라인 진단기 (storage-transfer-secure-uploader)

온프레미스 파일 서버에 보관된 대용량 영상(400GB 이상)을 Storage Transfer Service(STS)를 통해 Cloud KMS 암호화, 공개 접근 차단(PAP), 대역폭 제한 및 CRC32c 무결성 검증을 거쳐 Cloud Storage로 안전하게 이관하기 위한 사전 진단 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 온프레미스 NAS, SAN 스토리지에 적재된 수백 GB 이상 영상 데이터를 Vertex AI 멀티모달 분석용으로 클라우드에 안전하게 이관해야 할 때
- [ ] 업무망 포화를 막기 위해 정밀한 대역폭 제한(Bandwidth Throttling)과 STS 온프레미스 에이전트 풀 연결 상태를 사전 점검해야 할 때
- [ ] 전송 전 비식별화, CRC32c 체크섬 검증, 타깃 버킷 Cloud KMS CMEK 암호화 및 공개 접근 차단(PAP)을 일괄 검증하고자 할 때

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

```text
=====================================================================================
온프레미스 대용량 미디어 STS 전송 및 보안 무결성 사전 진단 리포트
진단 모드: 가상 실행 (Dry-run) | 대상 프로젝트: sample-project-id
타깃 버킷: gs://secure-media-archive | STS 에이전트 풀: on-prem-posix-pool (100 MB/s)
=====================================================================================
1. 온프렘 로컬 전처리     영상 비식별화 및 개인 식별 정보/번호판 마스킹   PASS
2. STS 에이전트 풀       에이전트 풀 상태 (on-prem-posix-pool)       PASS
3. 버킷 보안 통제        타깃 버킷 공개 접근 차단 (PAP)               PASS
4. 데이터 암호화         Cloud KMS CMEK 암호화 적용                   PASS
5. 무결성 검증 설정      CRC32c / MD5 체크섬 검증                     PASS
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

상세 CLI 옵션(`--project`, `--bucket`, `--agent-pool`, `--bandwidth-limit`) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 최소 IAM 권한

| 역할 (Role) | 최소 IAM 권한 |
| :--- | :--- |
| `스토리지 관리자(roles/storage.admin)` | `storage.buckets.get`, `storage.buckets.update` |
| `스토리지 전송 관리자(roles/storagetransfer.admin)` | `storagetransfer.agentpools.list`, `storagetransfer.jobs.create` |

### 핵심 조치 및 참조 링크
- Storage Transfer Service 온프레미스 콘솔 ( https://console.cloud.google.com/transfer/on-premises )
- 온프레미스 데이터 전송 개요 ( https://cloud.google.com/storage-transfer/docs/on-prem-overview )
- Cloud Storage 버킷 브라우저 ( https://console.cloud.google.com/storage/browser )
- 공개 접근 차단(PAP) 적용 가이드 ( https://cloud.google.com/storage/docs/public-access-prevention )
- 연계 Cloud Storage 버킷 및 리소스 생성 시 4대 표준 라벨을 필수로 적용한다:
  `--labels=managed-by=google-cloud-0-to-1,scenario=storage-transfer-secure-uploader,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~) 명세
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, 보안 전송 설계 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 상세 옵션, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 진단 도구는 전송 준비 상태를 검사하는 도구이며, 테스트용으로 생성한 전송 작업(Job)이나 에이전트 풀이 있다면 아래 명령어로 정리한다:

```bash
gcloud transfer jobs delete JOB_NAME --project=PROJECT_ID
gcloud transfer agent-pools delete AGENT_POOL --project=PROJECT_ID
```

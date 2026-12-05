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

# 테스트 설계서 (TDD): 엔터프라이즈 AI 앱 생애 주기 및 콜드라인 냉동 거버넌스 진단기

본 문서는 `app-lifecycle-manager`의 기능 요구 사항(`FR-01`~`FR-09`) 및 비기능 요구 사항(`NFR-01`~`NFR-04`)을 검증하기 위한 테스트 전략, 추적성 매핑(`SDD -> TDD`), 테스트 케이스(`TC-01`~`TC-06`), 기본 옵션 외 세부 CLI 호출 옵션 명세 및 합격 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 아키텍처와 기능 및 비기능 설계(`BR -> FR/NFR`)는 [SDD](SDD.md)를 참고한다.

---

## 1. 테스트 전략 및 범위 (Test Strategy & Scope)

- **CLI 인터페이스 검증**: `--help` 출력 및 `--check-duplicate`, `--restore-query`, `--region`, `-p`/`--project` 인자 파싱을 검증한다.
- **5단계 결정론적 가상 실행 검증 (`--dry-run`)**: 내장 7개 사내 앱 인벤토리로 시맨틱 중복 게이트 -> Hit/TTL 코호트 분류 -> GQL 블라스트 반경 분석 -> Coldline 타임캡슐 및 `rehydrate.sh` 합성 -> 자연어 복원 검색 전 과정을 외부 API 호출 없이 검증한다.
- **보안 및 블라스트 반경 가드 검증**: 평문 시크릿 4건 마스킹(`<REDACTED_SECRET_MANAGER_REF>`) 및 미차단 활성 호출자 거부(`ValueError`) 안전 게이트를 확인한다.

---

## 2. 테스트 추적성 매핑 (Traceability Matrix: SDD -> TDD)

| SDD 요구 사항 (`FR-*` / `NFR-*`) | 테스트 케이스 (`TC-*`) | 검증 방법 |
| :--- | :--- | :--- |
| **FR-01**, **FR-02** (시맨틱 중복 게이트 및 Aspect 등록) | **TC-02**, **TC-03** | 기본 및 커스텀 `--check-duplicate` 질의로 유사도 매칭 확인 |
| **FR-03** (파레토 4대 코호트 분류) | **TC-02** | 냉동 4건, 승격 1건, 기 냉동 1건, 활성 유지 1건 분류 확인 |
| **FR-04**, **FR-05** (GQL 리니지 및 업스트림/NHI 차단) | **TC-02**, **TC-04** | Property Graph DDL/GQL 및 결정론적 차단 명령어 생성 확인 |
| **FR-06**, **FR-07** (Coldline 타임캡슐 및 프로덕션 승격) | **TC-02**, **TC-05** | 평문 시크릿 살균, `rehydrate.sh`, Cloud Build 승격 패키지 확인 |
| **FR-08**, **FR-09** (자연어 복원 및 FinOps 영수증) | **TC-02**, **TC-03** | `--restore-query` 복원 명령어 및 순 절감액 `report.md` 확인 |
| **NFR-01**~**NFR-04** (무과금 가상 실행, 시크릿 제로 유출, 블라스트 게이트, 리전/모델 표준) | **TC-01**, **TC-02**, **TC-05**, **TC-06** | 5초 내 완료, 시크릿 미노출, `asia-northeast3`/`global` 확인 |

---

## 3. 테스트 케이스 상세 명세 (Test Cases: TC-01~)

### TC-01: CLI 도움말 및 옵션 출력 검증
- **검증 대상**: `NFR-01`
- **사전 조건**: Python 3 실행 환경
- **실행 명령**: `python diagnose.py --help`
- **기대 결과 (Pass 기준)**: 종료 코드 `0` 반환, 6개 CLI 옵션 및 기본값 정상 출력

### TC-02: 가상 실행 스모크 테스트 및 5단계 파이프라인 완주 검증
- **검증 대상**: `FR-01`~`FR-09`, `NFR-01`, `NFR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run`
- **기대 결과 (Pass 기준)**: 5초 내 종료 코드 `0` 반환, 5단계 파이프라인 완주 및 `sample-project-id` 기반 `report.md` 생성

### TC-03: 커스텀 중복 검사 및 복원 검색 질의 옵션 검증
- **검증 대상**: `FR-01`, `FR-08`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --check-duplicate "사내 휴가 규정 Q&A 챗봇" --restore-query "법인세 판례 검색"`
- **기대 결과 (Pass 기준)**: 커스텀 중복 검사 및 복원 검색 질의가 코사인 유사도 순위와 복원 명령어에 반영됨

### TC-04: BigQuery Graph 리니지 및 업스트림 차단 처방 검증
- **검증 대상**: `FR-04`, `FR-05`, `NFR-03`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 리니지 섹션 검사
- **기대 결과 (Pass 기준)**: `CREATE OR REPLACE PROPERTY GRAPH` DDL, GQL 쿼리 및 업스트림 트리거 5건 차단, NHI IAM 5건 회수 명령어 포함

### TC-05: 시크릿 마스킹 및 냉동 복원 체크리스트 검증
- **검증 대상**: `FR-06`, `FR-07`, `NFR-02`
- **사전 조건**: **TC-02** 선행 완료
- **실행 명령**: `python diagnose.py --dry-run` 후 `report.md` 시크릿 검사
- **기대 결과 (Pass 기준)**: 평문 시크릿 0건, `<REDACTED_SECRET_MANAGER_REF>` 마스킹, `rehydrate.sh` 및 프로덕션 승격 체크리스트 포함

### TC-06: 리전 배치 및 4대 표준 라벨링 준수 검증
- **검증 대상**: `NFR-04`
- **사전 조건**: GCP 인증 불필요
- **실행 명령**: `python diagnose.py --dry-run --region asia-northeast3`
- **기대 결과 (Pass 기준)**: 서울 리전(`asia-northeast3`), `global` 추론 리전, 4대 표준 라벨 플래그 반영 확인

---

## 4. 세부 CLI 호출 옵션 명세 (Advanced CLI Options for Testing)

기본 실행 모드(`--dry-run`, `--config`, 기본 실행) 외의 전체 CLI 호출 옵션은 다음과 같다:

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | GCP 과금이나 리소스 변경 없이 내장된 7개 사내 앱 인벤토리로 5단계 거버넌스를 가상 실행한다. |
| `--config` | `bool` (플래그) | `False` | 대화형 환경 설정 마법사를 실행하여 `.env` 파일을 생성한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 진단 대상 Google Cloud 프로젝트 ID를 지정한다. |
| `--check-duplicate` | `str` | `'재무팀 법인세 예규 및 조세심판원 판례 검색 웹앱'` | 1단계 개발 착수 전 시맨틱 중복 생성 방지 게이트에 사용할 자연어 앱 아이디어를 지정한다. |
| `--region` | `str` | `asia-northeast3` | 대상 인프라 리전을 지정한다. |
| `--restore-query` | `str` | `'조세심판원 법인세 판례 검색 웹앱'` | 5단계 자연어 시맨틱 복원 검색(Search-to-Restore)에 사용할 질의문을 지정한다. |

### 테스트 조합 호출 예시

```bash
# 1. 커스텀 중복 검사 및 복원 검색 질의 검증
python diagnose.py --dry-run --check-duplicate "사내 휴가 규정 Q&A 챗봇" --restore-query "법인세 판례 검색"

# 2. 특정 프로젝트 및 서울 리전 대상 실시간 진단 검증
python diagnose.py -p my-prod-project --region asia-northeast3
```

---

## 5. 테스트 환경, 모의 데이터 및 합격 기준 (Exit Criteria)

- **모의 데이터셋**: 내장 7개 엔터프라이즈 앱 인벤토리 및 멀티홉 리니지 시드 데이터(`sample-project-id`)를 사용한다.
- **합격 기준 (Exit Criteria)**:
  1. **TC-01**~**TC-06** 전 항목 `PASS` 및 종료 코드 `0` 반환.
  2. `report.md` 내 평문 시크릿, PII, 실환경 프로젝트 ID 0건 확인.
  3. 4대 표준 라벨(`managed-by=google-cloud-0-to-1,scenario=app-lifecycle-manager,env=sample,created-by=customer-engineer`) 누락 없음.

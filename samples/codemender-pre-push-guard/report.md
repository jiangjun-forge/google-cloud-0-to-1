<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
-->

> [!IMPORTANT]
> **구글 (Google LLC) 참조용 샘플 고지 사항**:
> 본 리포트는 Google LLC 참조용 샘플 진단기의 출력 결과다.

# CodeMender Git 푸시 사전 보안 검수 진단 리포트

- **진단 일시**: 2026-12-03 10:09:42 UTC
- **실행 모드**: `DRY-RUN (모의 시뮬레이션)`
- **대상 프로젝트**: `sample-project-id` (`global`)
- **모델 및 차단 임계치**: `gemini-4-hydrogen` / `--fail-on=CRITICAL,HIGH`
- **종합 판정**: **READY (푸시 가드레일 정상)** (`FAIL` 0건, `WARN` 0건)

---

## 1. 사전 검수 가드레일 점검 결과

| 점검 단계 | 상태 | 상세 결과 |
| :--- | :---: | :--- |
| 1. CodeMender CLI 설치 | `PASS` | cm version 0.23.0 (모의 시뮬레이션) |
| 2. cm health 인증 및 인가 | `PASS` | Endpoint https://aiplatform.googleapis.com (global) | Project sample-project-id -> HEALTHY |
| 3. Git pre-push 훅 구성 | `PASS` | cm find . --diff --quick -y --plain --fail-on=CRITICAL,HIGH --model=gemini-4-hydrogen (차단 정책 활성) |
| 4. 모의 취약점 차단 시뮬레이션 | `PASS` | CRITICAL/HIGH 0건 검출 -> 푸시 허용 (0건 누출) |

---

## 2. 권장 Git pre-push 실행 명령 및 4대 표준 라벨

```bash
cm find . --diff --quick -y --plain --fail-on=CRITICAL,HIGH --model=gemini-4-hydrogen
```

- **표준 라벨 규약**: `--labels=managed-by=google-cloud-0-to-1,scenario=codemender-pre-push-guard,env=sample,created-by=customer-engineer`
- CodeMender 공식 문서 ( https://cloud.google.com/gemini/docs/discover/codemender )

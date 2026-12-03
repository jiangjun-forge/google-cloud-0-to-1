# Gemini Enterprise 노코드 에이전트 벌크 팩토리 리포트

- **배치 ID**: `bulk-20261203-100941`
- **입력 소스**: `web` (목표 수량: 3건)
- **공개 범위**: `ALL_USERS`
- **표준 라벨**: `managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-agent,env=sample,created-by=customer-engineer,batch-id=bulk-20261203-100941`

## 1. 일괄 합성 결과

| 슬러그 (ID) | 에이전트 명칭 | 상태 |
| :--- | :--- | :--- |
| `ops-triage-agent` | [WEB] OPS Triage 에이전트 | `ALL_USERS 등록 준비` |
| `fin-triage-agent` | [WEB] FIN Triage 에이전트 | `ALL_USERS 등록 준비` |
| `hr-triage-agent` | [WEB] HR Triage 에이전트 | `ALL_USERS 등록 준비` |

## 2. 배치 승인 및 롤백 명령

```bash
# 배치 일괄 회수
python diagnose.py --cleanup-batch bulk-20261203-100941
```

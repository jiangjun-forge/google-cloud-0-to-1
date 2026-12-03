# Gemini Enterprise 사내 스킬 벌크 팩토리 리포트

- **배치 ID**: `bulk-20261203-100941`
- **입력 소스**: `github-skills` (목표 수량: 3건)
- **공개 범위**: `ALL_USERS`
- **표준 라벨**: `managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-skill,env=sample,created-by=customer-engineer,batch-id=bulk-20261203-100941`

## 1. 일괄 합성 결과

| 슬러그 (ID) | 슬래시 커맨드 | 스킬 명칭 | 상태 |
| :--- | :--- | :--- | :--- |
| `expense-draft-create` | `/expense-draft-create` | [GITHUB-SKILLS] Expense Draft 스킬 | `ALL_USERS 등록 준비` |
| `hr-draft-create` | `/hr-draft-create` | [GITHUB-SKILLS] Hr Draft 스킬 | `ALL_USERS 등록 준비` |
| `report-draft-create` | `/report-draft-create` | [GITHUB-SKILLS] Report Draft 스킬 | `ALL_USERS 등록 준비` |

- **중복 스킵된 슬러그**: `approval-draft-create`

## 2. 배치 승인 및 롤백 명령

```bash
# 배치 일괄 회수
python diagnose.py --cleanup-batch bulk-20261203-100941
```

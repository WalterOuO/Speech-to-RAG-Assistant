# 06: ASR 比較報告與規則 1

**What to build:** `report.py`：比較兩份 scores JSON，用 `decide` 判斷規則 1。產出 Markdown 和 JSON：
- 27 集合計
- 逐集數字
- 多對和少對的專有名詞清單
- 判定和理由，並註明「採用標準事先固定」

Source plan: Task 6

**Blocked by:** None (can start immediately)；scores 的格式依 Task 1 的 Interfaces

**Status:** ready-for-agent

- [ ] `test_term_changes_lists_gained_and_lost`、`test_report_states_rule_1_decision` 通過
- [ ] commit

# 22: exact McNemar、最小可偵測淨增、paired bootstrap

**What to build:** 比較兩個版本的統計工具：二元指標的雙尾 exact McNemar（`math.comb`，b+c=0 時 p=1，長度不同報錯）、翻盤 n 題時顯著所需的最小淨多對題數（做不到回 None）、連續指標的成對 bootstrap（10,000 次、固定 seed、2.5/97.5 百分位）。數值對照 `docs/evaluation-statistics.md`。

Source plan: Task 12 的 McNemar、min_detectable_net、paired_bootstrap

**Blocked by:** None (can start immediately)

**Status:** **待改寫**（spec RAGAS 修訂，2026-11-28）：只留成對 bootstrap，McNemar 和最小可偵測淨增廢除

- [ ] 六組 McNemar 參考值、四組 min_detectable_net、bootstrap 常數位移與 seed 決定性測試全部通過
- [ ] `DTEST tests/` 全部通過；commit

# 02: 🧑 人工關卡：起草並凍結排除區段

**What to build:** 用 baseline turbo 稿跑 `freeze_regions`，起草「連續 ≥ 30 字對不上」的區段，產出審查表（每段附參考稿和轉錄稿的開頭文字）。使用者逐段確認是不是廣告或片頭片尾，確認後凍結成 `eval/acqpod/frozen/asr_regions.json`。

Source plan: Task 2

**Blocked by:** 01

**Status:** ready-for-agent（需要使用者：停下來等使用者審完）

- [ ] 產出 `eval/results/03-asr/regions_draft.json` 和 `regions_review.md`
- [ ] 告知使用者審查方式後停下
- [ ] 凍結（已存在就不覆寫）；commit

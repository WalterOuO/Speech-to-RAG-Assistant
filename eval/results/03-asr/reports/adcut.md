# ASR 比較：adcut vs baseline

## 27 集合計

| 指標 | baseline | adcut | 差 |
|---|---|---|---|
| WER | 15.43% | 15.60% | +0.17 點 |
| 專有名詞 unique | 10258/11276 | 10108/11276 | -150 |
| 專有名詞 occurrence | 37806/40604 (93.1%) | 37328/40604 (91.9%) | -478 |
| 答案關鍵詞（ASR 稿） | 130/156 | 130/156 | +0 |
| 答案關鍵詞（參考稿） | 131/156 | 131/156 | |

## 逐集

| 集 | WER baseline | WER adcut | 專有名詞 baseline | 專有名詞 adcut |
|---|---|---|---|---|
| airbnb | 20.42% | 21.20% | 341/378 | 338/378 |
| amazon_web_services | 12.71% | 11.87% | 398/431 | 392/431 |
| amazoncom | 13.75% | 14.04% | 665/733 | 660/733 |
| arena_show_part_ii_brooks_running_with_ceo_jim_weber | 24.07% | 20.27% | 241/270 | 238/270 |
| berkshire_hathaway_part_i | 16.16% | 17.37% | 398/431 | 392/431 |
| bitcoin | 19.06% | 19.74% | 339/375 | 335/375 |
| costco | 13.12% | 12.84% | 399/425 | 396/425 |
| disney_plus | 16.87% | 17.92% | 393/423 | 391/423 |
| doordash | 18.54% | 20.38% | 370/410 | 366/410 |
| enron | 10.59% | 10.53% | 403/451 | 394/451 |
| ethereum_with_packy_mccormick | 18.59% | 18.63% | 417/457 | 415/457 |
| ftx_with_sam_bankmanfried_mario_gabriele | 20.55% | 17.95% | 210/239 | 203/239 |
| lvmh | 11.49% | 12.36% | 463/514 | 446/514 |
| nintendos_origins | 11.91% | 12.32% | 464/497 | 455/497 |
| nvidia_part_i_the_gpu_company_19932006 | 18.14% | 19.25% | 265/316 | 259/316 |
| nvidia_part_ii_the_machine_learning_company_20062022 | 17.92% | 18.44% | 306/356 | 298/356 |
| nvidia_part_iii_the_dawn_of_the_ai_era_20222023 | 10.80% | 10.91% | 335/367 | 328/367 |
| peloton | 17.78% | 17.13% | 275/309 | 269/309 |
| porsche_with_doug_demuro | 17.70% | 17.51% | 481/521 | 476/521 |
| qualcomm | 16.11% | 16.16% | 386/424 | 380/424 |
| renaissance_technologies | 10.49% | 9.60% | 364/395 | 352/395 |
| spacex | 20.81% | 21.67% | 389/426 | 384/426 |
| the_electronic_arts_ipo_with_trip_hawkins | 16.40% | 16.19% | 363/400 | 362/400 |
| the_nba | 18.25% | 19.23% | 520/564 | 516/564 |
| visa | 11.67% | 11.38% | 357/386 | 352/386 |
| walmart | 11.69% | 12.25% | 401/429 | 396/429 |
| whatsapp | 17.76% | 17.49% | 315/349 | 315/349 |

## 專有名詞變化

| 集 | 多對 | 少對 |
|---|---|---|
| airbnb | — | club, fortune, lps |
| amazon_web_services | — | fundrise, lp, nzs, pilot, talkback, vanta |
| amazoncom | — | federa, lp, lps, pilot, slack |
| arena_show_part_ii_brooks_running_with_ceo_jim_weber | — | soc, vanta, vantas |
| berkshire_hathaway_part_i | — | clemente, josh, lps, monday, q, tiny |
| bitcoin | — | ceo, ceos, slack, zoom |
| costco | — | blinkist, lp, statsig |
| disney_plus | — | benchmark, galaxy |
| doordash | — | club, dm, slack, x |
| enron | — | acq, benchmark, bezos, hr, lp, pilot, soc, vanta, vantas |
| ethereum_with_packy_mccormick | — | austin, lp |
| ftx_with_sam_bankmanfried_mario_gabriele | — | brady, heats, miami, pilot, slack, spf, tom |
| lvmh | — | adam, assembled, benchmark, blake, gamecraft, hollywood, iso, lasky, lp, mitch, pilot, pritzker, raji, robbins, soc, vanta, youtuber |
| nintendos_origins | — | acquireds, altimeter, ceo, iso, raji, reynolds, soc, statsig, vanta |
| nvidia_part_i_the_gpu_company_19932006 | — | lp, soc, softbank, spotify, vanta, vouch |
| nvidia_part_ii_the_machine_learning_company_20062022 | — | hr, lauren, lp, nick, soc, trovatrip, vanta, vantas |
| nvidia_part_iii_the_dawn_of_the_ai_era_20222023 | — | acq, doug, dougs, lp, porsche, statsig, zoom |
| peloton | — | bain, bill, christina, nzs, soc, vanta |
| porsche_with_doug_demuro | — | iso, lp, soc, vanta, zoom |
| qualcomm | — | brex, cfo, foundation, kindle, lp, pilot |
| renaissance_technologies | — | acq2, bill, fortune, iso, liraglutide, mcdermott, ozempic, semaglutide, servicenow, soc, vanta, zoom |
| spacex | — | campbell, lp, partner, patrick, profitwell |
| the_electronic_arts_ipo_with_trip_hawkins | — | vcs |
| the_nba | — | bloomberg, brotopia, thank, zoom |
| visa | — | acq2, ai, emails, slack, statsig |
| walmart | — | campbell, cfo, lp, lps, paddle |

## 規則 1 判定

**不採用**（採用標準事先固定：WER 下降 ≥ 0.3 個百分點或專有名詞 unique 多對 ≥ 2 個；而且 WER 上升 < 0.2 個百分點、專有名詞少對 ≤ 1 個、答案關鍵詞少對 0 個）

- WER 變化 +0.17 個百分點、專有名詞 -150，未達採用門檻
- 專有名詞少對 150 個（需 ≤ 1）

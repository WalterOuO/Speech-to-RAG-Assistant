# ASR 比較：dict vs baseline

## 27 集合計

| 指標 | baseline | dict | 差 |
|---|---|---|---|
| WER | 15.43% | 15.42% | -0.00 點 |
| 專有名詞 unique | 10258/11276 | 10261/11276 | +3 |
| 專有名詞 occurrence | 37806/40604 (93.1%) | 37814/40604 (93.1%) | +8 |
| 答案關鍵詞（ASR 稿） | 130/156 | 130/156 | +0 |
| 答案關鍵詞（參考稿） | 131/156 | 131/156 | |

## 逐集

| 集 | WER baseline | WER dict | 專有名詞 baseline | 專有名詞 dict |
|---|---|---|---|---|
| airbnb | 20.42% | 20.42% | 341/378 | 341/378 |
| amazon_web_services | 12.71% | 12.70% | 398/431 | 399/431 |
| amazoncom | 13.75% | 13.74% | 665/733 | 666/733 |
| arena_show_part_ii_brooks_running_with_ceo_jim_weber | 24.07% | 24.07% | 241/270 | 241/270 |
| berkshire_hathaway_part_i | 16.16% | 16.16% | 398/431 | 398/431 |
| bitcoin | 19.06% | 19.06% | 339/375 | 339/375 |
| costco | 13.12% | 13.12% | 399/425 | 398/425 |
| disney_plus | 16.87% | 16.86% | 393/423 | 393/423 |
| doordash | 18.54% | 18.54% | 370/410 | 371/410 |
| enron | 10.59% | 10.59% | 403/451 | 403/451 |
| ethereum_with_packy_mccormick | 18.59% | 18.58% | 417/457 | 418/457 |
| ftx_with_sam_bankmanfried_mario_gabriele | 20.55% | 20.55% | 210/239 | 210/239 |
| lvmh | 11.49% | 11.47% | 463/514 | 463/514 |
| nintendos_origins | 11.91% | 11.90% | 464/497 | 464/497 |
| nvidia_part_i_the_gpu_company_19932006 | 18.14% | 18.14% | 265/316 | 265/316 |
| nvidia_part_ii_the_machine_learning_company_20062022 | 17.92% | 17.92% | 306/356 | 306/356 |
| nvidia_part_iii_the_dawn_of_the_ai_era_20222023 | 10.80% | 10.79% | 335/367 | 336/367 |
| peloton | 17.78% | 17.78% | 275/309 | 275/309 |
| porsche_with_doug_demuro | 17.70% | 17.70% | 481/521 | 481/521 |
| qualcomm | 16.11% | 16.11% | 386/424 | 386/424 |
| renaissance_technologies | 10.49% | 10.50% | 364/395 | 363/395 |
| spacex | 20.81% | 20.81% | 389/426 | 389/426 |
| the_electronic_arts_ipo_with_trip_hawkins | 16.40% | 16.38% | 363/400 | 364/400 |
| the_nba | 18.25% | 18.26% | 520/564 | 520/564 |
| visa | 11.67% | 11.67% | 357/386 | 357/386 |
| walmart | 11.69% | 11.69% | 401/429 | 400/429 |
| whatsapp | 17.76% | 17.76% | 315/349 | 315/349 |

## 專有名詞變化

| 集 | 多對 | 少對 |
|---|---|---|
| amazon_web_services | kimmey | — |
| amazoncom | alberg | — |
| costco | — | galanti |
| doordash | kokonas | — |
| enron | calacanis | grubman |
| ethereum_with_packy_mccormick | federa | — |
| nvidia_part_iii_the_dawn_of_the_ai_era_20222023 | lochmiller | — |
| renaissance_technologies | — | chern |
| the_electronic_arts_ipo_with_trip_hawkins | markkula | — |
| the_nba | thorndike | rens |
| visa | stratechery | stanleys |
| walmart | — | jathan |

## 規則 1 判定

**採用**（採用標準事先固定：WER 下降 ≥ 0.3 個百分點或專有名詞 unique 多對 ≥ 2 個；而且 WER 上升 < 0.2 個百分點、專有名詞少對 ≤ 1 個、答案關鍵詞少對 0 個）

- 專有名詞多對 3 個（≥ 2）

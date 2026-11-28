# ASR 比較：hotwords vs baseline

## 27 集合計

| 指標 | baseline | hotwords | 差 |
|---|---|---|---|
| WER | 15.43% | 15.43% | +0.00 點 |
| 專有名詞 unique | 10258/11276 | 10280/11276 | +22 |
| 專有名詞 occurrence | 37806/40604 (93.1%) | 37934/40604 (93.4%) | +128 |
| 答案關鍵詞（ASR 稿） | 127/156 | 126/156 | -1 |
| 答案關鍵詞（參考稿） | 129/156 | 129/156 | |

## 逐集

| 集 | WER baseline | WER hotwords | 專有名詞 baseline | 專有名詞 hotwords |
|---|---|---|---|---|
| airbnb | 20.42% | 19.82% | 341/378 | 340/378 |
| amazon_web_services | 12.71% | 13.05% | 398/431 | 398/431 |
| amazoncom | 13.75% | 13.95% | 665/733 | 668/733 |
| arena_show_part_ii_brooks_running_with_ceo_jim_weber | 24.07% | 24.70% | 241/270 | 238/270 |
| berkshire_hathaway_part_i | 16.16% | 16.46% | 398/431 | 399/431 |
| bitcoin | 19.06% | 18.34% | 339/375 | 343/375 |
| costco | 13.12% | 13.16% | 399/425 | 401/425 |
| disney_plus | 16.87% | 16.53% | 393/423 | 393/423 |
| doordash | 18.54% | 17.74% | 370/410 | 373/410 |
| enron | 10.59% | 10.82% | 403/451 | 402/451 |
| ethereum_with_packy_mccormick | 18.59% | 18.58% | 417/457 | 415/457 |
| ftx_with_sam_bankmanfried_mario_gabriele | 20.55% | 20.31% | 210/239 | 208/239 |
| lvmh | 11.49% | 11.76% | 463/514 | 464/514 |
| nintendos_origins | 11.91% | 11.57% | 464/497 | 469/497 |
| nvidia_part_i_the_gpu_company_19932006 | 18.14% | 18.51% | 265/316 | 265/316 |
| nvidia_part_ii_the_machine_learning_company_20062022 | 17.92% | 18.29% | 306/356 | 306/356 |
| nvidia_part_iii_the_dawn_of_the_ai_era_20222023 | 10.80% | 10.98% | 335/367 | 335/367 |
| peloton | 17.78% | 16.92% | 275/309 | 277/309 |
| porsche_with_doug_demuro | 17.70% | 18.03% | 481/521 | 482/521 |
| qualcomm | 16.11% | 16.83% | 386/424 | 386/424 |
| renaissance_technologies | 10.49% | 10.71% | 364/395 | 364/395 |
| spacex | 20.81% | 19.76% | 389/426 | 396/426 |
| the_electronic_arts_ipo_with_trip_hawkins | 16.40% | 16.97% | 363/400 | 365/400 |
| the_nba | 18.25% | 18.18% | 520/564 | 520/564 |
| visa | 11.67% | 11.86% | 357/386 | 355/386 |
| walmart | 11.69% | 11.79% | 401/429 | 400/429 |
| whatsapp | 17.76% | 17.66% | 315/349 | 318/349 |

## 專有名詞變化

| 集 | 多對 | 少對 |
|---|---|---|
| airbnb | — | doordashs |
| amazon_web_services | ballmer, shel, workmail | faqs, pr, rosenthal |
| amazoncom | alberg, bureau, cotton, earthsea, marc | asins, mackenzies |
| arena_show_part_ii_brooks_running_with_ceo_jim_weber | — | brook, burke, coles |
| berkshire_hathaway_part_i | buffet, lowensteins, xprize | thousand, valley |
| bitcoin | defi, glen, matts, softbank, winklevii | tor |
| costco | carrefour, supercenter | — |
| disney_plus | comcasts, doctor, dvds | center, newman, robertson |
| doordash | doorfooddash, khosla, lin, pear, techcrunch, webvan | samberg, sv, w2 |
| enron | — | pai |
| ethereum_with_packy_mccormick | multicoin | mac, os, roxana |
| ftx_with_sam_bankmanfried_mario_gabriele | pm | spf, twenty, web |
| lvmh | commerciales, etudes | marche |
| nintendos_origins | babbages, dec, marc, pdp, quests | — |
| nvidia_part_i_the_gpu_company_19932006 | direct3d, directx, helmer, n64, opengl | da, jen, rr, vinci, web |
| nvidia_part_ii_the_machine_learning_company_20062022 | cerebrus, riva, wordnet | gp, icera, pr |
| nvidia_part_iii_the_dawn_of_the_ai_era_20222023 | xor | porsche |
| peloton | g, nordictrack, wilmington | k |
| porsche_with_doug_demuro | fuhrmann, marcus, vc | jaguars, karmann |
| qualcomm | gs | linkabits |
| spacex | bridenstine, dutch, everdream, india, q, tel, thefundedcom, thiel | ii |
| the_electronic_arts_ipo_with_trip_hawkins | alright, dons, radioshack, tetris | shack, woz |
| the_nba | nats, podoloff | scotia, vinnie |
| visa | — | hood, robin |
| walmart | skus | morita, supercenter |
| whatsapp | koum, nfw, november | — |

## 規則 1 判定

**不採用**（採用標準事先固定：WER 下降 ≥ 0.3 個百分點或專有名詞 unique 多對 ≥ 2 個；而且 WER 上升 < 0.2 個百分點、專有名詞少對 ≤ 1 個、答案關鍵詞少對 0 個）

- 專有名詞多對 22 個（≥ 2）
- 答案關鍵詞少對 1 個（需 0）

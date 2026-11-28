# ASR 比較：llm vs baseline

## 27 集合計

| 指標 | baseline | llm | 差 |
|---|---|---|---|
| WER | 15.43% | 15.43% | +0.00 點 |
| 專有名詞 unique | 10258/11276 | 10282/11276 | +24 |
| 專有名詞 occurrence | 37806/40604 (93.1%) | 37908/40604 (93.4%) | +102 |
| 答案關鍵詞（ASR 稿） | 130/156 | 131/156 | +1 |
| 答案關鍵詞（參考稿） | 131/156 | 131/156 | |

## 逐集

| 集 | WER baseline | WER llm | 專有名詞 baseline | 專有名詞 llm |
|---|---|---|---|---|
| airbnb | 20.42% | 20.45% | 341/378 | 341/378 |
| amazon_web_services | 12.71% | 12.74% | 398/431 | 400/431 |
| amazoncom | 13.75% | 13.75% | 665/733 | 665/733 |
| arena_show_part_ii_brooks_running_with_ceo_jim_weber | 24.07% | 24.06% | 241/270 | 240/270 |
| berkshire_hathaway_part_i | 16.16% | 16.18% | 398/431 | 398/431 |
| bitcoin | 19.06% | 19.02% | 339/375 | 340/375 |
| costco | 13.12% | 13.11% | 399/425 | 399/425 |
| disney_plus | 16.87% | 16.90% | 393/423 | 393/423 |
| doordash | 18.54% | 18.53% | 370/410 | 369/410 |
| enron | 10.59% | 10.54% | 403/451 | 406/451 |
| ethereum_with_packy_mccormick | 18.59% | 18.55% | 417/457 | 419/457 |
| ftx_with_sam_bankmanfried_mario_gabriele | 20.55% | 20.61% | 210/239 | 211/239 |
| lvmh | 11.49% | 11.52% | 463/514 | 465/514 |
| nintendos_origins | 11.91% | 11.94% | 464/497 | 467/497 |
| nvidia_part_i_the_gpu_company_19932006 | 18.14% | 18.14% | 265/316 | 266/316 |
| nvidia_part_ii_the_machine_learning_company_20062022 | 17.92% | 17.89% | 306/356 | 308/356 |
| nvidia_part_iii_the_dawn_of_the_ai_era_20222023 | 10.80% | 10.78% | 335/367 | 336/367 |
| peloton | 17.78% | 17.75% | 275/309 | 275/309 |
| porsche_with_doug_demuro | 17.70% | 17.68% | 481/521 | 481/521 |
| qualcomm | 16.11% | 16.17% | 386/424 | 385/424 |
| renaissance_technologies | 10.49% | 10.51% | 364/395 | 366/395 |
| spacex | 20.81% | 20.76% | 389/426 | 391/426 |
| the_electronic_arts_ipo_with_trip_hawkins | 16.40% | 16.40% | 363/400 | 364/400 |
| the_nba | 18.25% | 18.23% | 520/564 | 522/564 |
| visa | 11.67% | 11.71% | 357/386 | 359/386 |
| walmart | 11.69% | 11.68% | 401/429 | 403/429 |
| whatsapp | 17.76% | 17.77% | 315/349 | 313/349 |

## 專有名詞變化

| 集 | 多對 | 少對 |
|---|---|---|
| amazon_web_services | tegus, yegge | — |
| amazoncom | appletalk, omidyar, tarpenning | d, origins, sol |
| arena_show_part_ii_brooks_running_with_ceo_jim_weber | — | brook |
| bitcoin | defi | — |
| costco | carrefour | sonicares |
| doordash | — | w2 |
| enron | andersen, andersens, bahamian, dynegy | enteron |
| ethereum_with_packy_mccormick | neal, slockit, stephenson | erc20 |
| ftx_with_sam_bankmanfried_mario_gabriele | gisele | — |
| lvmh | loewe, sole | — |
| nintendos_origins | pdp, sakaguchi, yamaguchi | — |
| nvidia_part_i_the_gpu_company_19932006 | opengl, rippetoe | g |
| nvidia_part_ii_the_machine_learning_company_20062022 | adreno, krizhevsky, sutskever, wordnet | jp, morgan |
| nvidia_part_iii_the_dawn_of_the_ai_era_20222023 | sutskever | — |
| porsche_with_doug_demuro | fuhrmann | beatle |
| qualcomm | ericssons | darpanet, solanas |
| renaissance_technologies | ax, sutskever | — |
| spacex | kwajalein, mueller, thiel | origins |
| the_electronic_arts_ipo_with_trip_hawkins | ayrton, markkula, picassos | chicago, june |
| the_nba | ahl, nats | — |
| visa | bankamericard, fednow, stratechery, unionpay | accentures, stanleys |
| walmart | sinegal, sinegals | — |
| whatsapp | — | blackberries, sequoias |

## 規則 1 判定

**採用**（採用標準事先固定：WER 下降 ≥ 0.3 個百分點或專有名詞 unique 多對 ≥ 2 個；而且 WER 上升 < 0.2 個百分點、專有名詞少對 ≤ 1 個、答案關鍵詞少對 0 個）

- 專有名詞多對 24 個（≥ 2）

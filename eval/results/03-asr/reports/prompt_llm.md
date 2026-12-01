# ASR 比較：prompt_llm vs baseline

## 27 集合計

| 指標 | baseline | prompt_llm | 差 |
|---|---|---|---|
| WER | 15.43% | 15.44% | +0.01 點 |
| 專有名詞 unique | 10258/11276 | 10296/11276 | +38 |
| 專有名詞 occurrence | 37806/40604 (93.1%) | 37995/40604 (93.6%) | +189 |
| 答案關鍵詞（ASR 稿） | 130/156 | 130/156 | +0 |
| 答案關鍵詞（參考稿） | 131/156 | 131/156 | |

## 逐集

| 集 | WER baseline | WER prompt_llm | 專有名詞 baseline | 專有名詞 prompt_llm |
|---|---|---|---|---|
| airbnb | 20.42% | 19.85% | 341/378 | 340/378 |
| amazon_web_services | 12.71% | 13.10% | 398/431 | 399/431 |
| amazoncom | 13.75% | 13.99% | 665/733 | 670/733 |
| arena_show_part_ii_brooks_running_with_ceo_jim_weber | 24.07% | 24.65% | 241/270 | 238/270 |
| berkshire_hathaway_part_i | 16.16% | 16.50% | 398/431 | 398/431 |
| bitcoin | 19.06% | 18.41% | 339/375 | 342/375 |
| costco | 13.12% | 13.15% | 399/425 | 400/425 |
| disney_plus | 16.87% | 16.46% | 393/423 | 393/423 |
| doordash | 18.54% | 17.80% | 370/410 | 374/410 |
| enron | 10.59% | 10.84% | 403/451 | 405/451 |
| ethereum_with_packy_mccormick | 18.59% | 18.56% | 417/457 | 418/457 |
| ftx_with_sam_bankmanfried_mario_gabriele | 20.55% | 20.26% | 210/239 | 208/239 |
| lvmh | 11.49% | 11.85% | 463/514 | 464/514 |
| nintendos_origins | 11.91% | 11.61% | 464/497 | 470/497 |
| nvidia_part_i_the_gpu_company_19932006 | 18.14% | 18.52% | 265/316 | 265/316 |
| nvidia_part_ii_the_machine_learning_company_20062022 | 17.92% | 18.29% | 306/356 | 308/356 |
| nvidia_part_iii_the_dawn_of_the_ai_era_20222023 | 10.80% | 11.00% | 335/367 | 336/367 |
| peloton | 17.78% | 17.05% | 275/309 | 276/309 |
| porsche_with_doug_demuro | 17.70% | 17.99% | 481/521 | 481/521 |
| qualcomm | 16.11% | 16.91% | 386/424 | 386/424 |
| renaissance_technologies | 10.49% | 10.69% | 364/395 | 365/395 |
| spacex | 20.81% | 19.63% | 389/426 | 399/426 |
| the_electronic_arts_ipo_with_trip_hawkins | 16.40% | 16.95% | 363/400 | 369/400 |
| the_nba | 18.25% | 18.06% | 520/564 | 519/564 |
| visa | 11.67% | 11.92% | 357/386 | 353/386 |
| walmart | 11.69% | 11.80% | 401/429 | 403/429 |
| whatsapp | 17.76% | 17.73% | 315/349 | 317/349 |

## 專有名詞變化

| 集 | 多對 | 少對 |
|---|---|---|
| airbnb | — | doordashs |
| amazon_web_services | ballmer, shel, workmail, yegge | faqs, pr, rosenthal |
| amazoncom | alberg, bureau, cotton, earthsea, kilar, marc, omidyar, stewart | asins, mackenzies, millers |
| arena_show_part_ii_brooks_running_with_ceo_jim_weber | — | brook, burke, coles |
| berkshire_hathaway_part_i | lowensteins, xprize | thousand, valley |
| bitcoin | defi, glen, softbank, winklevii | tor |
| costco | carrefour, supercenter | sonicares |
| disney_plus | comcasts, doctor, dvds | center, newman, robertson |
| doordash | doorfooddash, khosla, lin, neumanns, pear, techcrunch, webvan | samberg, sv, w2 |
| enron | andersen, bahamian, dynegy | pai |
| ethereum_with_packy_mccormick | multicoin, slockit, stephenson | mac, os |
| ftx_with_sam_bankmanfried_mario_gabriele | pm | spf, twenty, web |
| lvmh | commerciales, etudes | marche |
| nintendos_origins | babbages, dec, marc, pdp, quests, sakaguchi | — |
| nvidia_part_i_the_gpu_company_19932006 | direct3d, directx, helmer, n64, opengl | da, jen, rr, vinci, web |
| nvidia_part_ii_the_machine_learning_company_20062022 | adreno, cerebrus, krizhevsky, riva, sutskever, wordnet | confluent, gp, icera, pr |
| nvidia_part_iii_the_dawn_of_the_ai_era_20222023 | ancients, sutskever, xor | okr, porsche |
| peloton | g, nordictrack, wilmington | blockbusters, k |
| porsche_with_doug_demuro | fuhrmann, marcus, vc | beatle, jaguars, karmann |
| qualcomm | ericssons, gs, verge | darpanet, linkabits, solanas |
| renaissance_technologies | ax, sutskever | shen |
| spacex | bridenstine, dutch, everdream, gwynne, india, kwajalein, q, ressi, tel, thefundedcom, thiel | ii |
| the_electronic_arts_ipo_with_trip_hawkins | alright, ayrton, dons, markkula, picassos, radioshack, tetris | shack |
| the_nba | nats, podoloff | scotia, sonic, vinnie |
| visa | fednow, stratechery | accentures, fidelities, hood, robin, stanleys, vanguards |
| walmart | builders, sinegal, skus | morita |
| whatsapp | koum, nfw, november, sonsini | blackberries, sequoias |

## 規則 1 判定

**採用**（採用標準事先固定：WER 下降 ≥ 0.3 個百分點或專有名詞 unique 多對 ≥ 2 個；而且 WER 上升 < 0.2 個百分點、專有名詞少對 ≤ 1 個、答案關鍵詞少對 0 個）

- 專有名詞多對 38 個（≥ 2）

# Benchmark results

25 questions · generator = MODEL_STRONG (`claude-sonnet-5-5`) · judge = same model, judge cost excluded

prices (USD per 1M tokens in / out, as recorded per row): strong 2 / 10 · fast 0.1 / 0.5

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---|---|---|---|---|---|---|
| closed_book | 14% | 0% | 5.00 | 1.0 | 80 / 502 | 0.0052 | 0 |
| flat | 94% | 93% | 2.36 | 1.0 | 1583 / 225 | 0.0054 | 0 |
| agentic | 92% | 92% | 3.95 | 2.2 | 3088 / 402 | 0.0051 | 0 |
| wiki | 84% | 93% | 2.28 | 1.0 | 3590 / 227 | 0.0094 | 0 |
| graph | 86% | 96% | 2.49 | 1.0 | 4458 / 244 | 0.0114 | 0 |
| hybrid | 86% | 95% | 2.37 | 1.0 | 4580 / 224 | 0.0114 | 0 |

## Accuracy by question type

| type | closed_book | flat | agentic | wiki | graph | hybrid |
|---|---|---|---|---|---|---|
| aggregation (n=2) | 0% | 75% | 75% | 75% | 75% | 50% |
| conflict (n=1) | 0% | 50% | 50% | 100% | 50% | 50% |
| cross_component (n=3) | 0% | 100% | 100% | 50% | 83% | 100% |
| multi_hop (n=4) | 0% | 88% | 88% | 88% | 75% | 100% |
| single_hop (n=13) | 15% | 100% | 96% | 88% | 92% | 92% |
| unanswerable (n=2) | 75% | 100% | 100% | 100% | 100% | – |

## One-off indexing cost

| index | LLM calls | tokens in / out | LLM time (s) | cost (USD) |
|---|---|---|---|---|
| wiki | 132 | 302713 / 140378 | 743.2 | 1.0527 |
| graph | 110 | 180238 / 107957 | 653.2 | 1.44 |

## Per-question scores

| id | type | closed_book | flat | agentic | wiki | graph | hybrid |
|---|---|---|---|---|---|---|---|
| q01 | single_hop | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q02 | single_hop | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q03 | single_hop | 0.5 | 1.0 | 1.0 | 1.0 | 0.5 | 0.5 |
| q04 | single_hop | 0.0 | 1.0 | 1.0 | 0.5 | 1.0 | 1.0 |
| q05 | single_hop | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q06 | multi_hop | 0.0 | 1.0 | 1.0 | 0.5 | 1.0 | 1.0 |
| q07 | aggregation | 0.0 | 0.5 | 0.5 | 1.0 | 0.5 | 0.5 |
| q08 | single_hop | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q09 | cross_component | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q10 | cross_component | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q11 | conflict | 0.0 | 0.5 | 0.5 | 1.0 | 0.5 | 0.5 |
| q12 | single_hop | 0.0 | 1.0 | 1.0 | 0.5 | 1.0 | – |
| q13 | single_hop | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | – |
| q14 | cross_component | 0.0 | 1.0 | 1.0 | 0.5 | 0.5 | – |
| q15 | single_hop | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | – |
| q16 | single_hop | 0.5 | 1.0 | 1.0 | 1.0 | 0.5 | – |
| q17 | multi_hop | 0.0 | 1.0 | 1.0 | 1.0 | 0.5 | – |
| q18 | multi_hop | 0.0 | 0.5 | 0.5 | 1.0 | 0.5 | – |
| q19 | single_hop | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | – |
| q20 | single_hop | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | – |
| q21 | aggregation | 0.0 | 1.0 | 1.0 | 0.5 | 1.0 | – |
| q22 | single_hop | 0.0 | 1.0 | 0.5 | 0.5 | 1.0 | – |
| q23 | multi_hop | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | – |
| q24 | unanswerable | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | – |
| q25 | unanswerable | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | – |

Prices come from PRICE_* in .env at run time (placeholders unless you set them); indexing cost is priced when the index is built. Latency = max(wall time, recorded LLM time): cache hits replay the original call latency.

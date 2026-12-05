# Offline investigation evaluation

Measured on Windows-10-10.0.26300-SP0 (AMD64); AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD, 12 logical CPUs.

Holdout: 40 cases. Calibration: 10 separate cases, 0 gate errors. Calibration selected the top-score threshold with the fewest errors on raw intake queries. The holdout pipeline searches with extracted summaries.

Thresholds: `{"min_top_score": 0.05, "min_chunk_score": 0.05, "min_supporting_chunks": 1}`

| Measure | Result |
|---|---|
| Extraction fields | 128/148 (86.5%) |
| Extraction exact match | 23/40 (57.5%) |
| Recall@5 | 26/28 (92.9%) |
| Recall@10 | 26/28 (92.9%) |
| Effective version in top 10 | 28/28 (100.0%) |
| Citation precision | 16/16 (100.0%) |
| Grounded sentences | 16/16 (100.0%) |
| Abstention precision | 12/37 (32.4%) |
| Abstention recall | 12/12 (100.0%) |

## Triage · severity

Accuracy 0/28 (0.0%)

| Expected | Proposed | Count |
|---|---|---:|
| critical | abstained | 9 |
| major | abstained | 8 |
| major | critical | 2 |
| minor | abstained | 8 |
| minor | critical | 1 |

## Triage · impact

Accuracy 3/28 (10.7%)

| Expected | Proposed | Count |
|---|---|---:|
| documentation | abstained | 8 |
| documentation | documentation | 1 |
| equipment | abstained | 8 |
| equipment | equipment | 2 |
| product | abstained | 9 |

## Triage · capa

Accuracy 2/28 (7.1%)

| Expected | Proposed | Count |
|---|---|---:|
| False | True | 1 |
| False | abstained | 8 |
| True | True | 2 |
| True | abstained | 17 |

## Stage latency

| Stage | n | p50 seconds | p95 seconds |
|---|---:|---:|---:|
| extraction | 40 | 30.212 | 50.940 |
| retrieval | 40 | 2.651 | 7.628 |
| similar | 40 | 0.331 | 0.902 |
| triage | 19 | 90.709 | 122.376 |
| narrative | 3 | 33.699 | 59.708 |

## Run identity

Generation parameters: `{"temperature": 0, "top_p": 1, "seed": 42, "context_length": 4096}`

- unsloth/Qwen3-4B-Instruct-2507-GGUF@a06e946bb6b655725eafa393f4a9745d460374c9 · `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`
- BAAI/bge-small-en-v1.5@5c38ec7c405ec4b44b94cc5a9bb96e735b38267a · `3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad`
- BAAI/bge-reranker-base@2cfc18c9415c912f9d8155881c133215df768a70 · `ced967c45fd1902eb92716c9ceeca7c95a936770ea9db611f5a841b926e33fbd`
- extraction/v1 · `b19bbdab67c08d448fa5e97919b5f6232c6557f848ff8ecacc7f4442893704c5`
- narrative/v1 · `2e25c8e86d54fa7842f16a9b75fd6920a608bf848044a22caa9cc5a7123158f6`
- triage/v1 · `9a36b8818159d50e75596d91a2f9595e188fcec1428b846b4ceaaf9a95bbc3b5`

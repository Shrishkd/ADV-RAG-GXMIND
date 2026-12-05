# Frozen model and prompt registry

Configuration freeze: 2026-12-05. The CPU generation server is llama.cpp b13004. Qwen uses Q4_K_M quantisation, a 4096-token context, seed 42, temperature 0, top-p 1, and an output cap of 512 tokens. Each request carries its Pydantic JSON Schema. The BGE embedding and reranking models use the staged safetensors files.

| Role | Model and immutable revision | Weight file | SHA-256 | Licence |
|---|---|---|---|---|
| llm | unsloth/Qwen3-4B-Instruct-2507-GGUF@a06e946bb6b655725eafa393f4a9745d460374c9 | Qwen3-4B-Instruct-2507-Q4_K_M.gguf | 3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597 | Apache-2.0 |
| embedder | BAAI/bge-small-en-v1.5@5c38ec7c405ec4b44b94cc5a9bb96e735b38267a | model.safetensors | 3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad | MIT |
| reranker | BAAI/bge-reranker-base@2cfc18c9415c912f9d8155881c133215df768a70 | model.safetensors | ced967c45fd1902eb92716c9ceeca7c95a936770ea9db611f5a841b926e33fbd | MIT |

| Prompt | Content SHA-256 |
|---|---|
| extraction/v1 | b19bbdab67c08d448fa5e97919b5f6232c6557f848ff8ecacc7f4442893704c5 |
| narrative/v1 | 2e25c8e86d54fa7842f16a9b75fd6920a608bf848044a22caa9cc5a7123158f6 |
| triage/v1 | 9a36b8818159d50e75596d91a2f9595e188fcec1428b846b4ceaaf9a95bbc3b5 |

The full file inventory covers tokenizers and configurations as well as weights. The evaluation records the actual calibration, coverage, accuracy and timing of this configuration. [Software inventory](../SBOM.md) ? [Evaluation report](../eval/report.md)

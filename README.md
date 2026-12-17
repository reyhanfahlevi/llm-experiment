# Local Open-Weight LLM Experiments (`RTX 4060 8GB` + `32 GB DDR5-6200`)

> **Executive Summary Report**: Read [**`SUMMARY.md`**](./SUMMARY.md) for the consolidated findings, benchmark tables, and recommended configurations across all 9 experiments.

Structured collection of local open-weight LLM experiments grouped by **model** and **experiment track**. Each experiment folder follows a consistent layout:

```text
experiment_XX_<model>_<topic>/
├── specs.md       # Hardware, model, engine flags, objective, and key findings
├── materials/     # Scripts, datasets, prompts, source code, or test assets
└── results/       # Benchmark JSONs, summary reports, and LLM-generated outputs
```

## Experiments Index

| # | Folder | Model(s) | Focus & Highlight |
| :-: | :--- | :--- | :--- |
| **01** | [`experiment_01_qwen2.5-7b_qwen3.5-9b_full_vram`](./experiment_01_qwen2.5-7b_qwen3.5-9b_full_vram) | `Qwen2.5-Coder-7B`, `Qwen3.5-9B` (`Q4_K_M` vs `IQ4_XS`) | Full-VRAM 8GB baseline, `IQ4_XS` (+17–22% decode, -939 MB VRAM), Constrained JSON (100%) |
| **02** | [`experiment_02_qwen3.6-35b-a3b_moe_kv_speculative`](./experiment_02_qwen3.6-35b-a3b_moe_kv_speculative) | `Qwen3.6-35B-A3B-UD-IQ4_XS` | MoE VRAM expert cache (`RustingStrata` vs `llama.cpp`), 32K KV quant, NIAH 16K (4/4), Speculative `suffix` (**74.6 tok/s**) |
| **03** | [`experiment_03_qwen3-coder-next-80b_vs_35b`](./experiment_03_qwen3-coder-next-80b_vs_35b) | `Qwen3-Coder-Next-80B-A3B` (`IQ2_M`) vs `35B-A3B` (`IQ4_XS`) | 80B @ 2-bit vs 35B @ 4-bit head-to-head on 8GB VRAM + 32GB RAM (`44/48` vs `38/48`) |
| **04** | [`experiment_04_qwen2.5-1.5b_qlora_sre`](./experiment_04_qwen2.5-1.5b_qlora_sre) | `Qwen2.5-1.5B-Instruct` (NF4 4-bit QLoRA) | SRE JSON classifier v1 (`60%`) → v2 with 22% general replay (**`90.0%`** exact, `2.87 GB` VRAM) |
| **05** | [`experiment_05_qwen3.5-9b_vlm`](./experiment_05_qwen3.5-9b_vlm) | `Qwen3.5-9B-IQ4_XS` + `mmproj-F16` | Local multimodal VLM on 8GB VRAM (`7,193 MiB`, **4/4 PASS @ 42.0 tok/s**) |
| **06** | [`experiment_06_rust_llm_router_guardrail`](./experiment_06_rust_llm_router_guardrail) | Multi-model (`9B` + `35B-A3B`) + `multilingual-e5-small` | Rust `axum` + `ort` semantic cache (**350.7x** speedup), auto-profile switching, & 11-rule command guardrail (**13/13** tests) |
| **07** | [`experiment_07_qwen4-35b-a3b_tuning_64k_niah`](./experiment_07_qwen4-35b-a3b_tuning_64k_niah) | `Qwen4-35B-A3B-UD-IQ4_XS` (+ MTP) | `RustingStrata v1.7.0` calibration (`80.1 tok/s`), 41-layer expert profiles, `gsm8k` **90%**, `ifeval` **84.4%**, & **47.3K NIAH 4/4** (`q8` +46.8% vs `q4`) |
| **08** | [`experiment_08_qwen4-35b-a3b_128k_agentic_apps`](./experiment_08_qwen4-35b-a3b_128k_agentic_apps) | `Qwen4-35B-A3B-UD-IQ4_XS` (`64K` & `128K` CUDA) | Autonomous coding agent trials: Python Task API (**17/17 PASS**) & Go [`fluxo`](https://github.com/leviantech/fluxo) Issue Tracker + Dark-Mode FE + QA (pushed to **85.9K ctx**) |
| **09** | [`experiment_09_qwen4-35b-a3b-heretic-v3_tuning_64k`](./experiment_09_qwen4-35b-a3b-heretic-v3_tuning_64k) | `Qwen4-35B-A3B-Uncensored-Heretic-v3` (`UD-IQ4_XS`) | LoRA vs merged GGUF, CUDA vs Vulkan, 64K `kv=q4` + `-AntiLoop` production session (**607 reqs**, **67.8–74.1 tok/s**, **87.4 tok/s** peak) |

## Hardware Profile
- **OS**: Windows 11
- **CPU**: AMD Ryzen 5 7600 (6C/12T, AM5)
- **GPU**: NVIDIA GeForce RTX 4060 (`8188 MiB` VRAM, `sm_89`)
- **RAM**: 32 GB DDR5-6200 MT/s (memtest stable)

# Experiment 07 — `Qwen4-35B-A3B` Tuning, `lm-eval`, & 64K CUDA NIAH (`q4` vs `q8`)

## Machine & Environment Specs
- **Host / OS**: Windows 11 (x86_64)
- **CPU**: AMD Ryzen 5 7600 (6C/12T, AM5)
- **GPU**: NVIDIA GeForce RTX 4060 (8,188 MiB VRAM, sm_89, Driver 610.88, CUDA 13.3)
- **RAM**: 32 GB DDR5-6200 MT/s (OC from 6000 MT/s, memtest stable, UCLK=MCLK 1:1)
- **NVIDIA Sysmem Fallback**: Prefer No Sysmem Fallback
- **Model Storage**: Local NVMe SSD (D:\LLM / D:\Project\llm-experiments\models)

## Experiment Config & Summary
- **Model**: `Qwen4-35B-A3B-UD-IQ4_XS` (`29.83 GiB`, 2-part split) + `mtp-Qwen4-35B-A3B-Q4_K_M.gguf` (`1.20 GiB`)
- **Engine**: `RustingStrata v1.7.0` (CUDA `sm_89` NVRTC 12.9 + Vulkan) & `llama.cpp b12973`
- **Objective**: Tune MTP (`mtp=2`), 41-layer domain expert profiles, Anti-Loop sampling, EleutherAI `lm-eval` (`gsm8k`, `ifeval`), and 64K NIAH (`47,298` prompt tokens) comparing `kv=q4` vs `kv=q8`.

## Key Findings
- **Calibration (`mtp=2, short=2049`)**: Boosted decode +78% (`44.9 → 80.1 tok/s`) with 41-layer domain expert profiles (`coding-backend.f32` +73% decode, 4.5x prefill vs wrong domain).
- **EleutherAI `lm-eval` (`think=off`)**: `gsm8k` **90.0%** (27/30), `ifeval` **84.44%** `inst_level` / **76.67%** `prompt_level`.
- **NIAH 64K (`47,298` prompt tokens)**: Both `q4` and `q8` scored **4 / 4 (100% recall)**; `kv=q8` was **+46.8% faster decode** (`32.99` vs `22.47 tok/s`) and **2.26x faster TTFT** (`56.18s` vs `127.26s`).

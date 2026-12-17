# Experiment 03 — `Qwen3-Coder-Next-80B-A3B` (`IQ2_M`) vs `Qwen3.6-35B-A3B` (`IQ4_XS`)

## Machine & Environment Specs
- **Host / OS**: Windows 11 (x86_64)
- **CPU**: AMD Ryzen 5 7600 (6C/12T, AM5)
- **GPU**: NVIDIA GeForce RTX 4060 (8,188 MiB VRAM, sm_89, Driver 610.88, CUDA 13.3)
- **RAM**: 32 GB DDR5-6200 MT/s (OC from 6000 MT/s, memtest stable, UCLK=MCLK 1:1)
- **NVIDIA Sysmem Fallback**: Prefer No Sysmem Fallback
- **Model Storage**: Local NVMe SSD (D:\LLM / D:\Project\llm-experiments\models)

## Experiment Config & Summary
- **Models**: `Qwen3-Coder-Next-UD-IQ2_M` (`23.25 GiB`, 2.7 bpw, 512 experts/layer) vs `Qwen3.6-35B-A3B-UD-IQ4_XS` (`16.51 GiB`, 4-bit)
- **Objective**: Test whether an 80B MoE compressed to 2-bit beats a 35B MoE at 4-bit on an 8GB VRAM + 32GB RAM PC.

## Key Findings
- **35B @ 4-bit wins overall**: **44/48 (91.7%)** vs **38/48 (79.2%)**, strict raw JSON **6/6 vs 1/6**, `-6.74 GiB` RAM footprint, and faster speculative refactor (**74.61 vs 37.64 tok/s**).
- `80B @ 2-bit` achieved higher raw synthetic decode (`49.6–57.6 tok/s`) due to tiny `431 MB/tok` active traffic, but lost JSON fidelity and leaked occasional multilingual artifacts.

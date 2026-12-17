# Experiment 05 — Local Vision-Language Model (`Qwen3.5-9B-IQ4_XS` + `mmproj-F16`)

## Machine & Environment Specs
- **Host / OS**: Windows 11 (x86_64)
- **CPU**: AMD Ryzen 5 7600 (6C/12T, AM5)
- **GPU**: NVIDIA GeForce RTX 4060 (8,188 MiB VRAM, sm_89, Driver 610.88, CUDA 13.3)
- **RAM**: 32 GB DDR5-6200 MT/s (OC from 6000 MT/s, memtest stable, UCLK=MCLK 1:1)
- **NVIDIA Sysmem Fallback**: Prefer No Sysmem Fallback
- **Model Storage**: Local NVMe SSD (D:\LLM / D:\Project\llm-experiments\models)

## Experiment Config & Summary
- **Model**: `Qwen3.5-9B-IQ4_XS` (`4.81 GiB`) + `mmproj-F16.gguf` (`875.6 MB`) on `llama-server` CUDA (`ctx=4096`)
- **Live VRAM**: `7,193 MiB` / `8,188 MiB` (zero Sysmem Fallback)
- **Objective**: Evaluate invoice OCR→JSON, Grafana dark-mode dashboard reading, architecture diagram understanding, and Rust compiler error screenshot debugging.

## Key Findings
- **4 / 4 PASS (100%)**, avg TTFT **`0.842s`**, avg decode **`42.01 tok/s`**.

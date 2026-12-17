# Experiment 05 — Local Vision-Language Model (`Qwen3.5-9B-IQ4_XS` + `mmproj-F16`)

- **Model**: `Qwen3.5-9B-IQ4_XS` (`4.81 GiB`) + `mmproj-F16.gguf` (`875.6 MB`) on `llama-server` CUDA (`ctx=4096`)
- **Live VRAM**: `7,193 MiB` / `8,188 MiB` (zero Sysmem Fallback)
- **Objective**: Evaluate invoice OCR→JSON, Grafana dark-mode dashboard reading, architecture diagram understanding, and Rust compiler error screenshot debugging.

## Key Findings
- **4 / 4 PASS (100%)**, avg TTFT **`0.842s`**, avg decode **`42.01 tok/s`**.

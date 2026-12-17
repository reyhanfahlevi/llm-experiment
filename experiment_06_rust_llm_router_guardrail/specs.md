# Experiment 06 — Rust LLM Router, ONNX Semantic Cache & Defensive Command Guardrail

## Machine & Environment Specs
- **Host / OS**: Windows 11 (x86_64)
- **CPU**: AMD Ryzen 5 7600 (6C/12T, AM5)
- **GPU**: NVIDIA GeForce RTX 4060 (8,188 MiB VRAM, sm_89, Driver 610.88, CUDA 13.3)
- **RAM**: 32 GB DDR5-6200 MT/s (OC from 6000 MT/s, memtest stable, UCLK=MCLK 1:1)
- **NVIDIA Sysmem Fallback**: Prefer No Sysmem Fallback
- **Model Storage**: Local NVMe SSD (D:\LLM / D:\Project\llm-experiments\models)

## Experiment Config & Summary
- **Stack**: Rust (`axum 0.7.5`, `ort 2.0.0-rc.15`, `tokenizers 0.21`, `Xenova/multilingual-e5-small` INT8 384-dim)
- **Objective**: Build a low-latency OpenAI-compatible local gateway with Fast/Heavy routing, semantic caching + numerical guard, automatic VRAM expert profile switching, and a defensive command guardrail inspecting `content` and `tool_calls`.

## Key Findings
- **Semantic Cache**: Paraphrase HIT in **`5.37 ms`** (**350.7x** faster than GPU), avg CPU embed **`2.5–2.85 ms`**, Numerical Guard safely bypasses mismatched numbers (`sim=0.9850`).
- **Defensive Command Guardrail (`guardrail.rs`)**: 11 high-risk command rules (`rm -rf /`, `curl | bash`, `iwr | iex`, encoded PowerShell, reverse shell, etc.), `GUARDRAIL_MODE=block|warn|off`, `POST /v1/guardrail/check`.
- **Verification**: **13 / 13** Rust unit tests PASS + **6 / 6** E2E checks PASS.

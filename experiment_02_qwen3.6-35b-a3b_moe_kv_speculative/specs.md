# Experiment 02 — MoE Offload, 32K KV Cache & Speculative Decoding (`Qwen3.6-35B-A3B`)

- **Model**: `unsloth/Qwen3.6-35B-A3B-GGUF` (`UD-IQ4_XS`, `16.51 GiB`, 256 experts / 8 active)
- **Engines**: `RustingStrata` Vulkan/CUDA (dynamic VRAM expert cache) vs `llama.cpp` CUDA (`-ot exps=CPU`)
- **Objective**: Benchmark dynamic VRAM expert caching, 16K–32K KV quantization (`f16` / `q8` / `q4`), NIAH recall, multi-step tool calling, and zero-VRAM speculative decoding (`suffix` / `ngram-map-k`).

## Key Findings
- **Dynamic Expert Cache**: `RustingStrata` caches ~2,600 hottest experts in 8GB VRAM (hit rate `76.7%`) → **36.5–53.3 tok/s** decode (~2x faster than `llama.cpp` `-ot exps=CPU` at `22.5 tok/s`).
- **Eval Score**: **44 / 48 (91.7%)** on the 24-prompt eval set, **5 / 5** multi-step tool calling, and **4 / 4** NIAH recall across `f16`/`q8`/`q4`.
- **Push >60 tok/s**: `--spec-type suffix` reached **74.61 tok/s** (+94.6%) on code refactoring.

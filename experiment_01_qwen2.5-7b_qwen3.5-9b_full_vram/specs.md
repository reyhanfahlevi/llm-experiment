# Experiment 01 — Full-VRAM Baseline (`Qwen2.5-Coder-7B` & `Qwen3.5-9B`)

- **Models**: `Qwen2.5-Coder-7B-Instruct` (`Q4_K_M`), `Qwen3.5-9B` (`Q4_K_M` vs `IQ4_XS`), `Qwen3.5-9B-Coder` (`Q4_K_S`)
- **Engines**: `llama.cpp` CUDA (`-ngl 99 -fa 1`) vs `RustingStrata` Vulkan & CUDA (NVRTC 12.9)
- **Objective**: Measure full-VRAM throughput (`pp512`, `pp2048`, `tg128`), `Q4_K_M` vs `IQ4_XS` quality/VRAM trade-off, and GBNF constrained JSON reliability.

## Key Findings
- **`IQ4_XS` beats `Q4_K_M` on `Qwen3.5-9B`**: `-939 MB` VRAM (`5,109 MB` vs `6,048 MB`), `+17–22%` faster decode (`50.1` vs `42.8 tok/s`), and higher eval score (`34/48` vs `30/48`).
- **Constrained Decoding (`json_schema`, `strict: true`)**: `llama-cuda` hits **100% raw & schema valid** (including 3/3 adversarial torture prompts) with ~0% speed penalty (`47.79 tok/s`).

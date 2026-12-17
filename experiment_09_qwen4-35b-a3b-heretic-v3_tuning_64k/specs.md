# Experiment 09 — `Qwen4-35B-A3B-Uncensored-Heretic-v3` CUDA 64K Tuning & Agentic Production

## Machine & Environment Specs
- **Host / OS**: Windows 11 (x86_64)
- **CPU**: AMD Ryzen 5 7600 (6C/12T, AM5)
- **GPU**: NVIDIA GeForce RTX 4060 (8,188 MiB VRAM, sm_89, Driver 610.88, CUDA 13.3)
- **RAM**: 32 GB DDR5-6200 MT/s (OC from 6000 MT/s, memtest stable, UCLK=MCLK 1:1)
- **NVIDIA Sysmem Fallback**: Prefer No Sysmem Fallback
- **Model Storage**: Local NVMe SSD (D:\LLM / D:\Project\llm-experiments\models)

## Experiment Config & Summary
- **Model**: `OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF` (`UD-IQ4_XS`, 2-part split: `19.11 GiB` shard 1 + `10.73 GiB` shard 2 hardlinked to Unsloth) + `mtp-Qwen4-35B-A3B-Q4_K_M.gguf` (`1.20 GiB`)
- **Engine**: `RustingStrata v1.7.0` CUDA (`sm_89`, NVRTC 12.9)
- **Production Config**: `.\use-profile-qwen4.ps1 -Profile default -Mode longctx64 -Backend cuda -Mtp 2 -Lan -Heretic -AntiLoop`
- **Clients Tested**: Built-in WebUI (`:8080`), 9Router, and Pi Coding Agent (`openai-completions` direct LAN)

## Key Findings (607 Requests, 378,933 Generated Tokens, up to 64,070 Context Tokens)
- **Runtime `--lora` vs Full Requantized GGUF**: Runtime LoRA dequantized 44 tensors to F32 (`792 MB`) and dropped GPU prefill buffer to `0 MB` (`~30 tok/s`). Merged full `UD-IQ4_XS` GGUF restored full `1,160 MB` GPU prefill and doubled decode speed.
- **CUDA (`sm_89`) vs Vulkan**: CUDA + `--mtp 2` + `64K` (`kv=q4`, `360 MB` KV, `1,435/10,496` experts resident) achieved **67.8–74.1 tok/s avg**, **87.4 tok/s peak**, **1,339.2 tok/s max prefill**, and **93.9%–99.7% speculative accept rate**.
- **Anti-Loop Sampling (`-AntiLoop`)**: `--temp 0.3 --top-p 0.85 --top-k 20 --presence-penalty 1.0 --dry-multiplier 0.8 --force-sampling` eliminated compaction repetition loops (`6,670 tok` compaction finished cleanly with `finish=stop`).
- **128K Head-to-Head vs Base `Qwen4-35B-A3B` (`Go + fluxo v0.4.0`, identical flags)**:
  - **Higher Speculative Draft Acceptance**: **`92.6%–95.2%`** vs Base `74.8%–81.2%` (+14–18 pp) → **+14–18% faster decode** (`62.1–73.8 tok/s` vs `53.1–62.0 tok/s`).
  - **Finish-to-Green**: **`22 / 22` Go tests PASS** (`TestDocs`, `TestAuth_*`, `TestProjects_*`, `TestIssues_*`, `TestComments_*`, `TestSSE_Events` in `0.11s`, `TestStore_*`) with natural `finish=stop`.
  - **Real `pi` CLI (`v0.73.1`) Frontend Trial (no turn cap)**: Built 3-column dark-mode SPA (`frontend/index.html`, `style.css`, `app.js` with `ReadableStream` SSE feed), mounted at `/ui/` in `app.go`, verified **`22 / 22` `go test` PASS** + `go build` PASS in **`2m56s`**!

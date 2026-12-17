# Phase 1.2 — MoE Offload Showdown (`Qwen3.6-35B-A3B-UD-IQ4_XS`)

**Model**: `unsloth/Qwen3.6-35B-A3B-GGUF` (`Qwen3.6-35B-A3B-UD-IQ4_XS.gguf`, **16.51 GiB**, `arch=qwen35moe`, `40 layers` — 30 DeltaNet + 10 Attention, `256 experts` / `8 active`)
**Hardware**: Ryzen 5 7600 (6C/12T AM5) | 32 GB DDR5-6200 | RTX 4060 8GB VRAM (`--vram-margin 800` / `-fitt 800`)
**Tanggal**: 2026-12-02

---

## 1. Benchmark Throughput (`ctx 4096`, `kv f16`, `reps 3`)

| Engine / Mode | Backend | `pp512` (tok/s) | `pp2048` (tok/s) | `tg128 @ 512` (tok/s) | `tg128 @ 2048` (tok/s) | Catatan / Offload Plan |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| **`RustingStrata 1.4.5`** | **Vulkan** | 72.6 *(warm 99.2)* | **317.4** (311.1–322.8) | 50.9 (48.5–53.0) | **38.5** (21.4–49.9) | `weights+state+scratch 2640 MB`, `expert slots 3728 MB`, **2640/10240** experts resident, hit rate **76.7%** |
| **`RustingStrata 1.4.5`** | **CUDA (NVRTC 12.9)** | **77.9** *(warm 104.0)* | 289.0 (260.9–315.1) | **53.3** (49.3–57.1) | 35.5 (27.0–47.7) | `weights+state+scratch 2624 MB`, `expert slots 3625 MB`, **2567/10240** experts resident, hit rate **73.3%** |
| **`llama.cpp b12919`** (`-ot exps=CPU`) | CUDA + Zen4 AVX-512 | 69.36 ± 11.18 | 84.31 ± 0.94 | 22.53 ± 0.64 | *(sama)* | Seluruh routed experts di DDR5-6200 (`-t 6 -ngl 99 -fa 1`) |
| **`llama.cpp b12919`** (`-fitt 800 -fitc 4096`) | CUDA + Zen4 AVX-512 | 102.39 ± 19.02 | 121.33 ± 3.01 | 22.23 ± 2.71 | *(sama)* | Auto-fit layer/expert ke VRAM dengan margin 800 MiB |

### Temuan Utama Benchmark MoE
1. **`RustingStrata` unggul ~1.6x–2.4x di decode dan ~2.6x–3.8x di prefill panjang**: Berkat *dynamic expert cache* (~25% expert terpanas disimpan di sisa VRAM dengan hit rate **73.3%–76.7%**), `RustingStrata` mencapai **50.9–53.3 tok/s** (pp512) dan **35.5–38.5 tok/s** (pp2048), jauh melampaui `llama.cpp` yang mentok di **~22.2–22.5 tok/s** (memory-bandwidth bound DDR5-6200).
2. **Prefill 2048 melonjak**: `RustingStrata` Vulkan tembus **317.4 tok/s** di `pp2048` vs `121.3 tok/s` (`-fitt 800`) dan `84.3 tok/s` (`-ot exps=CPU`).
3. **Sama-sama kencang di CUDA & Vulkan**: Di MoE 35B, performa CUDA dan Vulkan di `RustingStrata` hampir imbang (~44–45 tok/s rata-rata), dengan Vulkan sedikit unggul di `pp2048` & `tg128 @ 2048` dan CUDA unggul tipis di `pp512` & `tg128 @ 512`.

---

## 2. Perbandingan Mini Eval Set (24 Soal, 3-Way)

| Metrik | `Qwen2.5-Coder-7B` (`Q4_K_M`, `llama-cuda`) | `Qwen3.5-9B` (`Q4_K_M`, `rs-vulkan`, `think=off`) | `Qwen3.6-35B-A3B` (`UD-IQ4_XS`, `rs-vulkan`, `think=off`) |
| :--- | :---: | :---: | :---: |
| **Max Tokens** | 1024 | 1024 | 2048 |
| **Completed** | 24/24 | 24/24 | **24/24** |
| **Avg TTFT** | **0.089s** | 1.300s | 4.960s *(warmup #1 22.8s, warm ~3.1–6.0s)* |
| **Avg Decode** | **48.98 tok/s** | 41.55 tok/s | 36.50 tok/s *(naik hingga **45.06 tok/s** saat cache panas)* |
| **Raw JSON Valid** | 2/6 | **6/6** | **6/6** |
| **JSON Schema Valid** | 2/6 | 5/6 | **6/6 (100%)** |
| **Coding (/12)** | 5 / 12 | 4 / 12 | **11 / 12** |
| **JSON Extraction (/12)** | 5 / 12 | 8 / 12 | **11 / 12** |
| **Bahasa Indonesia (/12)** | 6 / 12 | **12 / 12** | 11 / 12 |
| **Reasoning (/12)** | 3 / 12 | 6 / 12 | **11 / 12** |
| **Total Skor (/48)** | **19 / 48 (39.6%)** | **30 / 48 (62.5%)** | **44 / 48 (91.7%)** |

### File Referensi
- [rs_qwen36-35b-a3b-iq4xs_cuda.json](file:///D:/Project/llm-experiments/benchmarks/rs_qwen36-35b-a3b-iq4xs_cuda.json)
- [rs_qwen36-35b-a3b-iq4xs_vulkan.json](file:///D:/Project/llm-experiments/benchmarks/rs_qwen36-35b-a3b-iq4xs_vulkan.json)
- [eval_rustingstrata-vulkan_qwen3.6-35b-a3b-iq4xs-nothink_20261202_142131.json](file:///D:/Project/llm-experiments/benchmarks/eval_rustingstrata-vulkan_qwen3.6-35b-a3b-iq4xs-nothink_20261202_142131.json)

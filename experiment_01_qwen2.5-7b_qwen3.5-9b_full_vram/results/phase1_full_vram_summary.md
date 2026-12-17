# Phase 1.1 — Full-VRAM Baseline Benchmark Summary

**Hardware**: Windows | AMD Ryzen 5 7600 (6C/12T, AM5) | 32 GB DDR5-6200 MT/s (memtest stabil) | NVIDIA GeForce RTX 4060 (8188 MiB VRAM, Driver 610.88, CUDA 13.3)
**Tanggal**: 2026-12-02
**Engines**:
- `llama.cpp` `b12919` (`92f76e5c5`, CUDA 12.4, `-ngl 99 -fa 1 -r 3`)
- `RustingStrata` `1.4.5` (Vulkan & CUDA via NVRTC 12.9.86, `--gpu --ctx 4096 --kv f16 --vram-margin 800 --reps 3`, default uncalibrated)

## Hasil Benchmark Full-VRAM (`pp512`, `pp2048`, `tg128`)

| Model | Quant | Size / Params | Engine / Backend | pp512 (tok/s) | pp2048 (tok/s) | tg128 (tok/s) | Catatan / VRAM Plan |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| `Qwen2.5-Coder-7B-Instruct` | `Q4_K_M` | 4.36 GiB / 7.62B | `llama.cpp` CUDA | 2378.00 ± 49.19 | 2332.77 ± 9.57 | **44.91 ± 0.35** | Tercepat keseluruhan (7B baseline) |
| `Qwen3.5-9B` | `Q4_K_M` | 5.23 GiB / 8.95B | `llama.cpp` CUDA | 2081.45 ± 41.07 | 2068.60 ± 10.64 | 39.90 ± 0.34 | Prefill unggul ~1.67x vs RustingStrata CUDA |
| `Qwen3.5-9B` | `Q4_K_M` | 5.23 GiB / 8.95B | `RustingStrata` Vulkan | 813.1 (warm 1157.0) | 1171.4 (1166.3–1180.4) | **42.8** (41.2–44.2) | `weights+state+scratch 6048 MB` (KV 128 MB @ 4K); decode 9B tercepat (+7.3% vs llama.cpp CUDA) |
| `Qwen3.5-9B` | `Q4_K_M` | 5.23 GiB / 8.95B | `RustingStrata` CUDA (NVRTC) | 1240.6 (1237.2–1243.5) | 1245.7 (1241.0–1251.1) | 33.5 / 33.4 | `weights+state+scratch 6060 MB` (uncalibrated defaults) |
| `Qwen3.5-9B-Coder` | `Q4_K_S` | 5.10 GiB / 9.20B | `llama.cpp` CUDA | 2108.94 ± 41.15 | 2124.23 ± 7.08 | **39.63 ± 1.11** | Stabil di ~39.6 tok/s |
| `Qwen3.5-9B-Coder` | `Q4_K_S` | 5.10 GiB / 9.20B | `RustingStrata` CUDA (NVRTC) | 1347.1 (1327.0–1373.6) | 1381.6 (1378.8–1384.0) | 38.4 / 38.2 | `weights+state+scratch 5248 MB` (KV 128 MB @ 4K); hampir menyamai llama.cpp CUDA |

## Key Takeaways
1. **Bebas VRAM Spill**: Seluruh model 7B–9B berjalan murni di 8 GB VRAM RTX 4060 dengan decode **33.4–44.9 tok/s** (tidak ada gejala Shared GPU Memory / sysmem fallback).
2. **Prefill vs Decode**: `llama.cpp` CUDA jauh lebih cepat saat prefill (~2069–2378 tok/s vs ~1171–1382 tok/s pada `RustingStrata` uncalibrated), penting untuk prompt panjang / RAG / coding context besar.
3. **Kejutan Vulkan Cooperative Matrix**: Pada `Qwen3.5-9B Q4_K_M`, `RustingStrata` **Vulkan** (42.8 tok/s) mengalahkan `llama.cpp` CUDA (39.90 tok/s, +7.3%) dan `RustingStrata` CUDA uncalibrated (33.5 tok/s, +28%). Perlu diuji ulang dengan `rustingstrata calibrate` serta dibandingkan lagi saat masuk **Phase 1.2 (MoE Offload 35B-A3B)**.

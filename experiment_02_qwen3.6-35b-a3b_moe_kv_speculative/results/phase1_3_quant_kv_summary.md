# Phase 1.3 — Quantization (`Q4_K_M` vs `IQ4_XS`) & KV Cache (`8K–32K`) Summary

**Tanggal**: 2026-12-02  
**Hardware**: Windows | AMD Ryzen 5 7600 (6C/12T AM5) | 32 GB DDR5-6200 MT/s | NVIDIA RTX 4060 (`8188 MiB` VRAM, Driver `610.88`)

---

## A. MoE Hybrid Long-Context KV Cache (`Qwen3.6-35B-A3B-UD-IQ4_XS` @ `ctx=32768`, `RustingStrata` Vulkan, `--vram-margin 800`)

`Qwen3.6-35B-A3B` memakai arsitektur hibrida (**30 layer Gated DeltaNet** ber-state konstan + hanya **10 layer Full Attention** dengan `n_head_kv=2, head_dim=256`). Oleh karena itu, memori KV pada `32K` sangat hemat (`640 MB` di `f16`). Mengompres KV membebaskan ratusan MB VRAM ekstra untuk menampung **resident experts**.

| KV Format | KV @ 32K | Plan (`weights+state+scratch`) | Expert Slots | Resident Experts | `pp512` (tok/s) | `pp8192` (tok/s) | `pp16384` (tok/s) | `pp30720` (tok/s) | Decode @ `16K` | Decode @ `30K` | Hit Rate (`pp16K` / `pp30K`) |
| :--- | ---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **`f16`** | `640 MB` | `3200 MB` | `3173 MB` | `2247 / 10240` (21.9%) | 55.4 | 549.1 | 621.2 | 334.8 | 44.9 tok/s | 35.3 tok/s | 72.8% / 69.3% |
| **`q8`** | `340 MB` | `2900 MB` | `3469 MB` | `2456 / 10240` (24.0%) | 57.1 | **569.0** | 631.1 | 304.0 | **46.8 tok/s** | **40.3 tok/s** | 75.4% / **72.2%** |
| **`q4`** | **`180 MB`** | **`2740 MB`** | **`3627 MB`** | **`2568 / 10240` (25.1%)** | **57.8** | 565.4 | **635.0** | **482.2** | 46.0 tok/s | 32.8 tok/s | **76.4%** / 63.0% |
| **`turbo4`** | — | — | — | — | — | — | — | — | — | — | *Unsupported di Vulkan (`--kv turbo* is not ready on Vulkan yet; use CUDA or q8/q4`)* |

---

## B. Long-Context Needle-in-a-Haystack (NIAH) Quality Test (`~11.050 token`, `ctx=16384`, `Qwen3.6-35B-A3B` Vulkan)

Menguji retensi 3 fakta tersembunyi (depth `~15%`, `~50%`, `~85%` di arsip log SRE Bahasa Indonesia `11.040–11.064` token) + 1 prompt ekstraksi JSON gabungan (`temperature=0.0`, `enable_thinking=false`). Data mentah: [phase1_3_niah_kv.json](file:///D:/Project/llm-experiments/benchmarks/phase1_3_niah_kv.json).

| KV Format | KV @ 16K | Plan (`weights+state+scratch`) | Resident Experts | Recall Score | Avg TTFT (`#1` cold / `#2–#4` warm cached) | Avg Decode |
| :--- | ---: | :---: | :---: | :---: | :---: | ---: |
| **`f16`** | `320 MB` | `2880 MB` | `2471 / 10240` | **4 / 4 (100%)** | `37.607s` (`81.68s` / `22.77–23.03s`) | 29.69 tok/s |
| **`q8`** | `170 MB` | `2730 MB` | `2576 / 10240` | **4 / 4 (100%)** | `42.104s` (`91.53s` / `25.47–25.88s`) | 25.61 tok/s |
| **`q4`** | **`90 MB`** | **`2650 MB`** | **`2631 / 10240`** | **4 / 4 (100%)** | `38.416s` (`82.61s` / `23.42–24.19s`) | **30.41 tok/s** |

* **Prefix Caching Bonus**: Pada prompt `#2`–`#4`, `RustingStrata` memakai ulang prefix cache sehingga `TTFT` pada dokumen `11K` token turun hampir **3.5x** (`~82s` → `~23s`).

---

## C. Classic Dense GQA Transformer KV Scaling (`Qwen2.5-Coder-7B-Instruct Q4_K_M`, `llama.cpp CUDA -fa 1 -r 2`)

Menguji arsitektur Dense GQA klasik (`28 layers Full Attention`, `n_head_kv=4`, bobot `4.36 GiB`). Data: [llama_dense7b_kv_f16.json](file:///D:/Project/llm-experiments/benchmarks/llama_dense7b_kv_f16.json), [llama_dense7b_kv_q8_0.json](file:///D:/Project/llm-experiments/benchmarks/llama_dense7b_kv_q8_0.json), [llama_dense7b_kv_q4_0.json](file:///D:/Project/llm-experiments/benchmarks/llama_dense7b_kv_q4_0.json).

| Depth (`n_depth`) | `f16` `pp512` | `f16` `tg128` | `q8_0` `pp512` | `q8_0` `tg128` | `q4_0` `pp512` | `q4_0` `tg128` |
| :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`0`** | 2684.58 tok/s | **51.50 tok/s** | 2679.86 tok/s | 51.40 tok/s | **2707.98 tok/s** | 50.01 tok/s |
| **`8192`** | 2006.00 tok/s | **45.45 tok/s** | 1953.56 tok/s | 42.98 tok/s | **2020.10 tok/s** | 42.63 tok/s |
| **`16384`** | 1621.89 tok/s | **43.39 tok/s** | **1625.05 tok/s** | 39.93 tok/s | 1506.07 tok/s | 35.83 tok/s |
| **`30720`** | **1219.33 tok/s** | **36.10 ± 3.38 tok/s** | 1181.01 tok/s | 31.78 tok/s | 1187.60 tok/s | 32.28 tok/s |

* **Kenapa `f16` lebih cepat hingga `30K`?** Karena `4.36 GiB` model + `~1.64 GiB` KV (`30K`) = `~6.0 GiB` (masih muat dalam 8 GB VRAM RTX 4060), sehingga CUDA FlashAttention menjalankan kernel Tensor Core `FP16` murni tanpa biaya dequantisasi `q8_0`/`q4_0` di tiap step attention. Kompresi KV baru wajib di Dense GQA jika memakai model `9B` (`>16K` ctx) atau `7B` (`>40K` ctx).

---

## D. Quantization Showdown: `Qwen3.5-9B` (`Q4_K_M` vs `IQ4_XS`)

Evaluasi head-to-head pada setting identik (`ctx=4096`, `max_tokens=1024`, `thinking=off`, `RustingStrata Vulkan`, `constrained=false`). File `IQ4_XS`: [eval_rustingstrata-vulkan_qwen3.5-9b-iq4xs-nothink_20261202_161709.json](file:///D:/Project/llm-experiments/benchmarks/eval_rustingstrata-vulkan_qwen3.5-9b-iq4xs-nothink_20261202_161709.json).

| Metrik | `Qwen3.5-9B-Q4_K_M` | `Qwen3.5-9B-IQ4_XS` (`4.25 bpw` + Imatrix) | Selisih |
| :--- | :---: | :---: | :---: |
| **Disk / Tensor Size** | `5.23 GiB` | **`4.81 GiB`** (`4.80 GiB` weights) | **-430 MiB** |
| **RustingStrata VRAM Plan (`4K`)** | `6048 MB` | **`5109 MB`** | **-939 MB headroom!** |
| **Bench `pp2048` (`rs-vulkan`)** | 1171.4 tok/s | **1380.9 tok/s** | **+17.9%** |
| **Bench `tg128` (`rs-vulkan`)** | 42.8 tok/s | **50.1 / 49.6 tok/s** | **+16.5%** |
| **Bench `tg128` (`llama-cuda`)** | 39.90 tok/s | **48.85 tok/s** | **+22.4%** |
| **Eval Avg TTFT / Decode** | `1.300s` / `41.55 tok/s` | **`0.915s` / `44.90 tok/s`** | **-29.6% TTFT / +8.1% dec** |
| **Raw JSON / Schema Valid** | `6/6` raw / `5/6` schema | **`6/6` raw / `6/6` schema (100%)** | +1 schema pass |
| **Coding (/12)** | 4 / 12 | **6 / 12** | **+2** |
| **JSON Extraction (/12)** | 8 / 12 | **10 / 12** | **+2** |
| **Bahasa Indonesia (/12)** | **12 / 12** | 11 / 12 | -1 |
| **Reasoning (/12)** | 6 / 12 | **7 / 12** | **+1** |
| **Total Eval Score (/48)** | **30 / 48 (62.5%)** | **34 / 48 (70.8%)** | **+4 poin (+8.3%)** |

---

## E. Rekomendasi Pengaturan Harian (RTX 4060 8 GB + 32 GB DDR5-6200)

1. **Daily Driver Utama (`Qwen3.6-35B-A3B-UD-IQ4_XS` via `RustingStrata` Vulkan)**:
   - Gunakan `--kv q8` sebagai sweet spot (`340 MB` KV @ `32K`, NIAH **4/4**, decode tertinggi **40.3 tok/s** @ `30K` & **46.8 tok/s** @ `16K`), atau `--kv q4` jika ingin memaksimalkan `pp30720` (`482.2 tok/s`, NIAH tetap **4/4**).
2. **Model Cepat Full-VRAM (`Qwen3.5-9B-IQ4_XS`)**:
   - Jauh lebih unggul daripada `Q4_K_M`: lebih hemat **939 MB VRAM** (aman buat context 16K–32K), lebih cepat **~17–22%**, dan lebih akurat (**34/48** vs **30/48**, **6/6** JSON Schema).
3. **Dense Coding 7B (`Qwen2.5-Coder-7B-Q4_K_M` via `llama.cpp CUDA -fa 1`)**:
   - Biarkan KV di **`f16`** selama context $\le 32K$ agar CUDA FlashAttention bekerja penuh tanpa overhead dequantisasi (`43.39–51.50 tok/s`).

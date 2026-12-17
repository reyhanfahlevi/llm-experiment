# Benchmark & Eval — `Qwen4-35B-A3B-UD-IQ4_XS` (`llama.cpp b12973`)

**Model**: `unsloth/Qwen4-35B-A3B-GGUF` (`UD-IQ4_XS`, 2-part split: **19.11 GiB** MoE + **10.73 GiB** PLE n-gram table = **29.83 GiB**, `arch=qwen4exp`, `56.38B` total params / `3B` active, native 1M context)
**MTP Draft**: `ggml-org/Qwen4-35B-A3B-GGUF` (`mtp-Qwen4-35B-A3B-Q4_K_M.gguf`, **1.20 GiB**)
**Engine**: `llama.cpp b12973` (CUDA 12.4 + Zen4 AVX-512, `--lazy-mode auto`)
**Hardware**: Ryzen 5 7600 (6C/12T AM5) | 32 GB DDR5-6200 | RTX 4060 8GB VRAM
**Tanggal**: 2026-12-04

---

## 1. Benchmark Throughput (`llama-bench`, `ctx 4096`, `kv f16`, `reps 3`)

| Model & Engine | Mode / Offload | `pp512` (tok/s) | `pp2048` (tok/s) | `tg128` (tok/s) | Catatan |
| :--- | :--- | ---: | ---: | ---: | :--- |
| **`Qwen4-35B-A3B` (`llama.cpp b12973`)** | **`-ot exps=CPU` (`-lzm auto`)** | 108.74 ± 37.33 | **391.07 ± 18.93** | **33.99 ± 1.52** | **+51% decode & 4.6x pp2048** vs Qwen3.6 di `llama.cpp` |
| **`Qwen4-35B-A3B` (`llama.cpp b12973`)** | **`-fitt 800 -fitc 4096` (`-lzm auto`)** | **423.58 ± 34.37** | 383.13 ± 55.17 | 24.66 ± 6.56 | Prefill pendek tercepat, tapi decode lebih lambat dari `exps=CPU` |
| *Baseline: `Qwen3.6-35B-A3B` (`llama.cpp b12919`)* | `-ot exps=CPU` | 69.36 ± 11.18 | 84.31 ± 0.94 | 22.53 ± 0.64 | Baseline `llama.cpp` kemarin |
| *Baseline: `Qwen3.6-35B-A3B` (`RustingStrata 1.4.5`)* | Vulkan (dynamic expert cache) | 72.6 *(warm 99.2)* | 317.4 | **50.9** *(pp512)* / 38.5 *(pp2048)* | `RustingStrata` belum support arsitektur Qwen4 (latest `v1.4.6`) |

---

## 2. Tes Native Speculative Decoding (`--spec-type draft-mtp`)

Diuji pada `llama-server` (`-ot exps=CPU -t 6 -ngl 99 -fa 1 -lzm auto`, 3 prompt: coding, penjelasan teknis, JSON):

| Mode | P1 Coding (tok/s) | P2 Teknis (tok/s) | P3 JSON (tok/s) | Acceptance Rate |
| :--- | ---: | ---: | ---: | :---: |
| **Baseline (`-ot exps=CPU`, tanpa MTP)** | **25.50** | **29.61** | **29.50** | — |
| **MTP (`mtp-Q4_K_M`, `--spec-draft-n-max 5 -ngld 99`)** | 11.71 | 16.30 | 23.86 | 22%–47% |

**Temuan**: Saat routed experts di-offload ke CPU (`-ot exps=CPU`), verifikasi batch 6 token paralel dari MTP mengaktifkan jauh lebih banyak unique expert (dari 256 expert) per step sehingga bandwidth DDR5 menjadi bottleneck. **Tanpa MTP lebih cepat** di rig 8GB VRAM.

---

## 3. Perbandingan Mini Eval Set (24 Soal, `think=off`, unconstrained)

| Metrik | `Qwen3.6-35B-A3B` (`rs-vulkan`, `think=off`) | `Qwen4-35B-A3B` (`llama-cuda b12973`, `think=off`) | Delta |
| :--- | :---: | :---: | :---: |
| **Completed** | 24/24 | **24/24** | — |
| **Avg TTFT** | 4.960s *(warmup 22.8s)* | **2.376s** *(warmup 20.8s, warm 1.07–2.29s)* | **2.1x lebih cepat** |
| **Avg Decode** | **36.50 tok/s** | 35.50 tok/s *(warm 35.3–37.5 tok/s)* | Imbang (~97% speed RS!) |
| **Raw JSON Valid** | **6/6** | 1/6 *(5/6 valid jika markdown fence di-strip)* | Qwen4 membungkus ```` ```json ```` |
| **JSON Schema Valid (raw)** | **6/6 (100%)** | 1/6 | Perlu `--constrained` / `response_format` |
| **Coding (/12)** | 11 / 12 | **12 / 12** | **+1** |
| **JSON Extraction (/12)** | **11 / 12** | 6 / 12 | **-5** (4x fence, 1x salah hitung `json-05`) |
| **Bahasa Indonesia (/12)** | 11 / 12 | **12 / 12** | **+1** |
| **Reasoning (/12)** | 11 / 12 | **11 / 12** | Imbang (selip `4 vs 5 jam` di `reason-04`) |
| **Non-JSON Subtotal (/36)** | 33 / 36 (91.7%) | **35 / 36 (97.2%)** | **+2 poin** |
| **Total Skor (/48)** | **44 / 48 (91.7%)** | **41 / 48 (85.4%)** | -3 poin (karena markdown fence JSON) |

### 4. Follow-Up Re-Test: `--constrained` & `think=on`

| Konfigurasi | JSON Extraction (/12) | Reasoning (/12) | Total Gabungan (/48) | Catatan |
| :--- | :---: | :---: | :---: | :--- |
| `think=off`, unconstrained | 6 / 12 *(raw 1/6)* | 11 / 12 | 41 / 48 (85.4%) | Hilang 4 poin karena ```` ```json ```` fence |
| **`think=off`, `--constrained`** | **10 / 12** *(raw 6/6, schema 6/6)* | 11 / 12 | **45 / 48 (93.8%)** | **Mengalahkan `Qwen3.6-35B-A3B` (44/48)** di 31.9 tok/s |
| **`think=on`, `--constrained`** | **12 / 12 (100%!)** *(raw 6/6, schema 6/6)* | **2/2 di `reason-04`** *(4 jam exact)* | **48 / 48 (100%)*** | *Catatan: `reason-05/06` overthink >9.5k–14k chars tanpa `--reasoning-budget` hingga habis `max_tokens=4096`* |

**Rekomendasi Setting Produksi `Qwen4-35B-A3B` (`llama.cpp b12973`)**:
- Engine flags: `-ngl 99 -fa 1 -ot exps=CPU -t 6 -lzm auto --jinja` (tanpa MTP di rig 8GB VRAM).
- Untuk JSON extraction: wajib pakai `--constrained` (`response_format: json_schema`) + `think=on` dengan `--reasoning-budget 1024`.
- Untuk Reasoning: aktifkan `think=on` **dengan cap `--reasoning-budget 1024–1536`** agar tidak overthink sampai memotong jawaban final.

### File Referensi
- [llama_qwen4-35b-a3b-iq4xs_expscpu.json](file:///D:/Project/llm-experiments/benchmarks/llama_qwen4-35b-a3b-iq4xs_expscpu.json)
- [llama_qwen4-35b-a3b-iq4xs_fit800.json](file:///D:/Project/llm-experiments/benchmarks/llama_qwen4-35b-a3b-iq4xs_fit800.json)
- [eval_llama-cuda_qwen4-35b-a3b-iq4xs-nothink_20261204_112613.json](file:///D:/Project/llm-experiments/benchmarks/eval_llama-cuda_qwen4-35b-a3b-iq4xs-nothink_20261204_112613.json)
- [eval_llama-cuda_qwen4-35b-a3b-iq4xs-nothink-constrained_20261204_123011.json](file:///D:/Project/llm-experiments/benchmarks/eval_llama-cuda_qwen4-35b-a3b-iq4xs-nothink-constrained_20261204_123011.json)
- [eval_llama-cuda_qwen4-35b-a3b-iq4xs-think-constrained-json_20261204_123247.json](file:///D:/Project/llm-experiments/benchmarks/eval_llama-cuda_qwen4-35b-a3b-iq4xs-think-constrained-json_20261204_123247.json)
- [eval_llama-cuda_qwen4-35b-a3b-iq4xs-think-reason_20261204_124116.json](file:///D:/Project/llm-experiments/benchmarks/eval_llama-cuda_qwen4-35b-a3b-iq4xs-think-reason_20261204_124116.json)

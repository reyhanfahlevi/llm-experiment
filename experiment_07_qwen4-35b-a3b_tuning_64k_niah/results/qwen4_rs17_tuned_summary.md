# Benchmark & Eval — `Qwen4-35B-A3B-UD-IQ4_XS` Tuned (`RustingStrata v1.7.0` + MTP + Expert Profiles)

**Model**: `unsloth/Qwen4-35B-A3B-GGUF` (`UD-IQ4_XS`, 2-part split, `arch=qwen4exp`)  
**MTP Draft**: `ggml-org/Qwen4-35B-A3B-GGUF` (`mtp-Qwen4-35B-A3B-Q4_K_M.gguf`)  
**Engine**: `RustingStrata v1.7.0` (Vulkan on RTX 4060 8GB, Ryzen 5 7600, 32 GB DDR5-6200)  
**Tuned Flags**: `--gpu --backend vulkan --ctx 8192 --kv q8 --vram-margin 750 --mtp-model ... --spec-type ngram-map-k --think false`  
**Calibrated Auto-Params**: `chunk=4096`, `mtp=2`, `short=2049`  
**Tanggal**: 2026-12-08

---

## 1. Kalibrasi (`rustingstrata calibrate`, `pp=512,2048`, `tg=64`)

| Konfigurasi | Prefill (tok/s) | Decode (tok/s) | MTP Draft Acceptance |
| :--- | ---: | ---: | :---: |
| Baseline (`mtp=0`, `short=32`) | 181 | 44.9 | — |
| `mtp=0`, `short=2049` | 146 | 52.3 | — |
| `mtp=1`, `short=2049` | 133 | 75.4 | 98.4% |
| **`mtp=2`, `short=2049` (BEST)** | **131** | **80.1** *(mean 79.7)* | **88.0%** |
| `mtp=4`, `short=2049` | 128 | 60.2 | 62.1% |

---

## 2. Domain Expert Profiles 41-Layer + MTP (`profiles/qwen4-35b-a3b/`)

Semua 5 profil domain dibangun ulang dengan `--mtp-model` + `--ctx 8192` sehingga berukuran **41 layer (`41.984` B, `10.496` experts)** dan meng-cache baik expert base maupun expert layer MTP di VRAM (`1.742 / 10.496` experts).

A/B verification pada prompt fresh Go LRU Cache (`n=192`, `ctx=8192`, `kv=q8`, `--mtp-model`, `mtp=2`):

| Profil Aktif | Prefill | Decode | Expert Hit Rate | Cache Swaps |
| :--- | :---: | :---: | :---: | :---: |
| Lama 40-layer (`coding-backend`, tanpa MTP cache) | 6.34 tok/s | 19.09 tok/s | 59.3% | 521 |
| Salah domain 41-layer (`general-id.f32`) | 9.15 tok/s | 23.18 tok/s | 52.6% (41,649 miss) | 1,119 |
| **Cocok domain 41-layer (`coding-backend.f32`)** | **41.44 tok/s (4.5×)** | **40.10 tok/s (+73%)** | **69.5% (+16.9 pp)** | **539 (-52%)** |

Overlap Top-1742 (budget VRAM RTX 4060 aktual dengan MTP): `coding-web` vs `general-id` hanya **21.5%** dan `coding-backend` vs `general-id` **24.0%** (vs Qwen3.6 Top-2560 **52.3%**), membuktikan routing MoE Qwen4 jauh lebih terspesialisasi per domain.

---

## 3. Mini Eval Set (24 Soal, `think=off`, unconstrained)

| Metrik | `Qwen3.6-35B-A3B` (`rs 1.4.5`) | `Qwen4-35B-A3B` (`llama.cpp b12973`) | **`Qwen4-35B-A3B` (`rs 1.7.0` Tuned + MTP)** |
| :--- | :---: | :---: | :---: |
| **Completed** | 24/24 | 24/24 | **24/24** |
| **Avg TTFT** | 4.960 s | **2.376 s** | 3.132 s |
| **Avg Decode** | 36.50 tok/s | 35.50 tok/s | **38.25 tok/s** *(peak **47.65 tok/s**)* |
| **Raw JSON Valid** | 6/6 | 1/6 *(fenced 5/6)* | 1/6 *(fenced 5/6)* |

---

## 4. EleutherAI `lm-evaluation-harness` (`--limit 30`, `think=off`)

Dijalankan melalui `local-chat-completions` ke `http://127.0.0.1:8080/v1/chat/completions`:

| Task | Config | Metrik | Skor | Catatan |
| :--- | :---: | :--- | :---: | :--- |
| **`gsm8k`** | 5-shot, `limit=30` | `strict-match` / `flexible-extract` | **90.0%** (`0.9000 ± 0.0557`, 27/30) | Decode **47.9–58.8 tok/s**, hit rate **69–71%**, spec accept **71–81%** |
| **`ifeval`** | 0-shot, `limit=30` | `inst_level_strict` / `loose` | **84.44%** (`0.8444`) | `strict == loose`, patuh format ketat meski `think=off` |
| **`ifeval`** | 0-shot, `limit=30` | `prompt_level_strict` / `loose` | **76.67%** (`0.7667 ± 0.0785`, 23/30) | Total 30 soal selesai dalam 331s (~11.1s/soal) |

---

## File Referensi
- [profiles_report.json](file:///D:/Project/llm-experiments/profiles/qwen4-35b-a3b/profiles_report.json)
- [strata-Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002-calib-report.json](file:///D:/Project/llm-experiments/benchmarks/calibrate_qwen4/strata-Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002-calib-report.json)
- [eval_rustingstrata-vulkan_qwen4-35b-a3b-iq4xs-rs17-mtp2-nothink_20261208_162712.json](file:///D:/Project/llm-experiments/benchmarks/eval_rustingstrata-vulkan_qwen4-35b-a3b-iq4xs-rs17-mtp2-nothink_20261208_162712.json)
- [run_qwen4_tuned_bench.ps1](file:///D:/Project/llm-experiments/scripts/run_qwen4_tuned_bench.ps1)

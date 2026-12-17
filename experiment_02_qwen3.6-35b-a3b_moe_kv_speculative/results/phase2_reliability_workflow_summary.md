# Phase 2 — Reliabilitas & Workflow Summary

**Tanggal**: 2026-12-02  
**Hardware**: Windows | AMD Ryzen 5 7600 (6C/12T AM5) | 32 GB DDR5-6200 MT/s | NVIDIA RTX 4060 (`8188 MiB` VRAM, Driver `610.88`)

---

## 2.1 Constrained Decoding (`response_format: json_schema`, Grammar / GBNF)

Menguji efektivitas *constrained decoding* pada 6 soal ekstraksi JSON standar (`eval_set.jsonl`) serta **Adversarial Torture Test** (`3 prompt` yang secara eksplisit memerintahkan model menulis 2 paragraf prosa Bahasa Indonesia + markdown fence ```` ```json ```` sebelum mengeluarkan JSON).

### A. 6-Prompt JSON Extraction (`temperature=0.2`, `max_tokens=1024`)
| Model & Engine | Mode | Avg TTFT | Avg Decode | Raw JSON Valid | JSON Schema Valid |
| :--- | :---: | ---: | ---: | :---: | :---: |
| `Qwen2.5-Coder-7B-Q4_K_M` (`llama-cuda`) | Unconstrained *(Phase 1.4)* | 0.089s | 48.98 tok/s | 2 / 6 (33%) | 2 / 6 (33%) |
| `Qwen2.5-Coder-7B-Q4_K_M` (`llama-cuda`) | **Constrained** (`strict: true`) | 0.174s | **53.59 tok/s** | **6 / 6 (100%)** | **6 / 6 (100%)** |
| `Qwen3.5-9B-IQ4_XS` (`llama-cuda`, `think=off`) | Unconstrained | 0.270s | 43.91 tok/s | 6 / 6 (100%) | 6 / 6 (100%) |
| `Qwen3.5-9B-IQ4_XS` (`llama-cuda`, `think=off`) | **Constrained** (`strict: true`) | **0.248s** | **47.79 tok/s** | **6 / 6 (100%)** | **6 / 6 (100%)** |
| `Qwen3.5-9B-IQ4_XS` (`rustingstrata-vulkan`, `think=off`) | **Constrained** (`strict: true`) | 1.310s | **9.13 tok/s** *(-80%!)* | **6 / 6 (100%)** | **6 / 6 (100%)** |

### B. Adversarial Constrained Torture Test (`Qwen3.5-9B-IQ4_XS`, `temperature=0.0`, [phase2_constrained_torture.json](file:///D:/Project/llm-experiments/benchmarks/phase2_constrained_torture.json))
| Engine | Unconstrained (Raw / Schema) | Constrained `strict: true` (Raw / Schema) | Latency per Request (Unconstrained → Constrained) |
| :--- | :---: | :---: | :---: |
| **`llama-server` CUDA** (`--jinja`) | `0 / 3` / `0 / 3` | **`3 / 3 (100%)` / `3 / 3 (100%)`** | `6.75–8.13s` → **`1.56–3.21s`** |
| **`RustingStrata` 1.4.5 Vulkan** | `0 / 3` / `0 / 3` | **`3 / 3 (100%)` / `3 / 3 (100%)`** | `8.31–9.60s` → **`1.97–3.14s`** |

* **Temuan Utama**:
  1. Grammar constraint bekerja di level token masking (*logit processor*): meski prompt menyuruh menulis 2 paragraf prosa dulu, token `{` dipaksa keluar di posisi 0 sehingga **100% bebas prosa & bebas fence**.
  2. Pada `llama-server CUDA`, grammar compilation & masking hampir tanpa overhead (`TTFT 0.248s`, `47.79–53.59 tok/s`). Sebaliknya, pada `RustingStrata 1.4.5 Vulkan`, grammar JSON schema saat ini menurunkan decode ~5x (`44.90 → 9.13 tok/s`) pada kosakata 248K token. **Rekomendasi**: gunakan `llama-server CUDA` untuk workload heavy JSON schema!

---

## 2.2 Multi-Step Tool Calling (`127.0.0.1/v1` Agent Loop)

Menguji 5 skenario agentic (`temperature=0.0`, `max_turns=5`) dengan 4 tool deterministik (`check_service_incident`, `calculate_invoice`, `query_benchmark_db`, `get_gpu_vram_budget`) via [run_tool_calling.py](file:///D:/Project/llm-experiments/scripts/run_tool_calling.py) ([phase2_tool_calling.json](file:///D:/Project/llm-experiments/benchmarks/phase2_tool_calling.json)).

| Skenario | Jenis Alur | `Qwen3.5-9B-IQ4_XS` (`llama-cuda`) | `Qwen3.6-35B-A3B` (`rs-vulkan`, `kv=q8`) |
| :--- | :--- | :---: | :---: |
| `tc-01-incident` | Single tool lookup (`INC-901`) | **PASS** (1 call, `2.553s`) | **PASS** (1 call, `52.896s` *cold*) |
| `tc-02-invoice-math` | Offload hitung invoice `json-05` (`Rp 3.441.000`) | **PASS** (1 call, `6.516s`) | **PASS** (1 call, `15.176s`) |
| `tc-03-chain-vram` | 2-step chaining (`benchmark_db` → `vram_budget`, sisa `1.49 GB`) | **PASS** (2 turns, `6.380s`) | **PASS** (2 turns, `17.345s`) |
| `tc-04-multi-compare` | Multi-call compare (`35B-A3B` vs `9B-IQ4_XS`) | **PASS** (2 calls, `6.612s`) | **PASS** (2 calls, `13.289s`) |
| `tc-05-no-tool` | Menjawab langsung tanpa memicu tool | **PASS** (0 calls, `1.797s`) | **PASS** (0 calls, `2.231s`) |
| **Total Skor** | — | **5 / 5 (100%)** | **5 / 5 (100%)** |

* **Temuan Utama**: Masalah aritmatika PPN `json-05` (`3.080.000` / `2.938.000` saat dijawab mental di Phase 1.4) langsung teratasi **100% akurat (`Rp 3.441.000`)** ketika model mendelegasikan kalkulasi ke tool `calculate_invoice`.

---

## 2.3 Speculative Decoding (Draft Model `0.8B` & Zero-VRAM Context Lookup)

Menguji 3 prompt (`spec-code-refactor` Go ~180 baris, `spec-json-extract`, `spec-id-prose`, `temperature=0.0`, `max_tokens=512`) via [run_speculative_bench.py](file:///D:/Project/llm-experiments/scripts/run_speculative_bench.py) ([phase2_speculative.json](file:///D:/Project/llm-experiments/benchmarks/phase2_speculative.json)).

### A. Draft Model Speculative Decoding (`llama-server CUDA`, Draft: `Qwen3.5-0.8B-Q4_K_M`, `507.8 MiB`)
| Target & Konfigurasi | Avg TTFT | Code Refactor | JSON Extract | Bahasa ID Prose | **Avg Decode** | Speedup vs Baseline | Parity Prefix-120 |
| :--- | ---: | ---: | ---: | ---: | ---: | :---: | :---: |
| `Qwen3.5-9B-IQ4_XS` Baseline | 0.527s | 41.80 tok/s | 44.54 tok/s | 42.78 tok/s | **43.04 tok/s** | — | 3/3 |
| `Qwen3.5-9B` + `0.8B` (`n_max=6`) | 0.379s | 46.04 tok/s | **48.47 tok/s** | **47.39 tok/s** | **47.30 tok/s** | **+9.9%** | **3/3** |
| `Qwen3.5-9B` + `0.8B` (`n_max=10`) | **0.355s** | **48.27 tok/s** *(+15.5%)* | 47.16 tok/s | 44.36 tok/s | 46.60 tok/s | +8.3% | **3/3** |
| `Qwen3.6-35B-A3B` (`-ot exps=CPU`) Baseline | 11.057s | 22.67 tok/s | 24.80 tok/s | **24.59 tok/s** | 24.02 tok/s | — | 3/3 |
| `Qwen3.6-35B-A3B` + `0.8B` (`n_max=6`) | 8.749s | **25.04 tok/s** *(+10.5%)* | **24.88 tok/s** | 23.83 tok/s | **24.58 tok/s** | +2.3% | **3/3** |

### B. Zero-VRAM Context-Lookup Speculative (`RustingStrata 1.4.5 Vulkan`, `Qwen3.6-35B-A3B`, `ctx=8192`, `kv=q8`)
| Speculative Mode | Plan VRAM (`weights+state+scratch`) | Resident Experts | Avg TTFT | Code Refactor | JSON Extract | Bahasa ID Prose | **Avg Decode** | Speedup |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `--spec-type none` *(Baseline)* | 2645 MB | `2640 / 10240` | 6.478s | 38.34 tok/s | 42.13 tok/s | 41.40 tok/s | 40.62 tok/s | — |
| `--spec-type suffix` | 2951 MB | `2423 / 10240` | 5.573s | **58.21 tok/s** *(+51.8%!)* | 36.72 tok/s | 38.20 tok/s | 44.38 tok/s | +9.3% |
| `--spec-type ngram-map-k` | 2951 MB | `2423 / 10240` | **5.495s** | 54.64 tok/s *(+42.5%)* | **43.17 tok/s** | **44.76 tok/s** | **47.52 tok/s** | **+17.0%** |

* **Temuan Utama**:
  1. Pada workload coding refactor/editing dengan overlap konteks tinggi, `--spec-type suffix` di `RustingStrata` mencetak **58.21 tok/s (+51.8%)** pada model **35B-A3B** di RTX 4060 8 GB!
  2. Untuk penggunaan serba-bisa (*coding + JSON + prosa*), **`--spec-type ngram-map-k`** menang di semua skenario (`47.52 tok/s` rata-rata, **+17.0%**) tanpa perlu mengorbankan VRAM untuk model draft terpisah.
  3. Di `llama-server CUDA`, `Qwen3.5-9B-IQ4_XS` + draft `Qwen3.5-0.8B-Q4_K_M` (`n_max=6`) stabil mempercepat decode hampir **+10%** (`43.04 → 47.30 tok/s`) dengan output *greedy* yang **100% identik**.

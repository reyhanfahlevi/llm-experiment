# Opsi A & Opsi B Summary — Push >60 tok/s & 80B-A3B (2-bit) vs 35B-A3B (4-bit)

**Hardware:** AMD Ryzen 5 7600 (6C/12T Zen 4 AVX-512) · 32 GB DDR5-6200 (`UCLK=MCLK 1:1`) · NVIDIA GeForce RTX 4060 8 GB (`8188 MiB`) · Windows

---

## 1. Opsi A — Pushing `Qwen3.6-35B-A3B-UD-IQ4_XS` (`16.51 GiB`) Past 60 tok/s

- **Calibration (`rustingstrata calibrate`):** `best chunk=2048 mtp=0 short=32`, score **`1.994x`** vs default baseline.
- **Tuned Speculative Benchmark (`benchmarks/push60_qwen36_35b.json`, `--kv q4 --vram-margin 512 --fast-cpu`):**

| Config | `spec-code-refactor` | `spec-json-extract` | `spec-id-prose` | Peak `tok/s` | Notes |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Baseline (`rs-vulkan --kv q8 --vram-margin 800`, Phase 2.3) | 38.34 | 42.12 | 41.39 | 42.12 | Stable, no VRAM spill |
| `tuned_base_fastcpu_m512` (`spec=none`) | 28.89 | 18.76 | 22.84 | 28.89 | `--vram-margin 512` (`6662 MB`) + ~1.2 GB Windows brushed 8 GB VRAM edge |
| `tuned_ngram_fastcpu_m512` (`ngram-map-k`) | 46.79 | 47.42 | 35.12 | 47.42 | Solid uplift on structured prompts |
| **`tuned_suffix_fastcpu_m512` (`suffix`, n_max=16)** | **74.61** | 40.31 | 35.84 | **74.61** | **`+94.6%`** vs baseline on code refactor (split VRAM + RAM!) |
| `tuned_hybrid_draft08b_ngram` (`0.8B` draft + `ngram`) | 48.20 | **59.27** | 42.88 | **59.27** | **`+40.7%`** on JSON extraction |

---

## 2. Opsi B — `Qwen3-Coder-Next-UD-IQ2_M` (`80B-A3B`, `23.25 GiB`, 2.7 bpw)

### 2.1 Architecture & Engine Comparison (Step 2)
- Architecture: `qwen3next`, 48 layers (36 Gated DeltaNet + 12 Attention), **512 experts/layer**, **10 active** (`24,576` total routed experts), `n_nextn = 0`.
- RustingStrata VRAM Plan (`--ctx 8192 --kv q8 --vram-margin 800`): `weights+state+scratch 2298 MB` (KV `102 MB`), `expert slots 4075 MB`, **`4,536 / 24,576`** resident experts (**18.5%** resident, **`82.9%` hit rate**, `0` worker stalls), active traffic **`431.2 MB/token`**.
- Calibration (`rustingstrata calibrate`): `best chunk=2048 mtp=0 short=32`, score **`1.429x`** vs baseline, measured **`57.6 tok/s`** decode.

| Engine / Backend | `pp 512` (tok/s) | `pp 2048` (tok/s) | `tg 128` Decode (tok/s) | Speedup vs llama.cpp |
| :--- | :---: | :---: | :---: | :---: |
| `llama.cpp` CUDA (`-ot exps=CPU`, 6T Zen 4) | 48.23 | 69.72 | 20.83 | 1.00x |
| **`RustingStrata` Vulkan (`--kv q8 --vram-margin 800`)** | **67.9** *(114.4 warm)* | **305.3** | **49.6 avg / 55.5 peak** | **2.38x–2.66x** *(pp2048: 4.38x)* |

### 2.2 Tuning & Speculative Decoding (`benchmarks/bench_80b_a3b_tuned.json`)

| Config (`--vram-margin 800`) | `spec-code-refactor` | `spec-json-extract` | `spec-id-prose` | Avg `tok/s` | Peak `tok/s` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `80b_base_q8` (`spec=none`) | 33.90 | 40.41 | 37.27 | 37.19 | 40.41 |
| `80b_base_q4_fastcpu` (`spec=none`) | 34.30 | 39.41 | 36.70 | 36.80 | 39.41 |
| **`80b_ngram_q4_fastcpu` (`ngram-map-k`, n=12)** | 37.01 | **40.86** | 37.07 | **38.31** | **40.86** |
| `80b_suffix_q4_fastcpu` (`suffix`, n=16) | **37.64** | 32.27 | 31.79 | 33.90 | 37.64 |

> **Why `suffix` did not jump 80B to 70+ tok/s like 35B:** With **512 experts/layer** (2x as many as 35B-A3B's 256), verifying a batch of 16 speculative draft tokens activates far more distinct experts in parallel, causing heavier RAM cache misses on DDR5.

---

## 3. Head-to-Head Showdown: `80B-A3B (2-bit)` vs `35B-A3B (4-bit)`

| Metric | **`Qwen3.6-35B-A3B-UD-IQ4_XS`** (4-bit) | **`Qwen3-Coder-Next-UD-IQ2_M`** (2-bit) | Winner |
| :--- | :---: | :---: | :---: |
| File Size / RAM Pressure (on 32 GB PC) | **16.51 GiB** *(~13 GB free for OS+IDE)* | 23.25 GiB *(~6–7 GB free — tight!)* | **35B-A3B** |
| Resident Experts in 8 GB VRAM | `2,456–3,031 / 10,240` (~24–30%) | `4,536 / 24,576` (~18.5%, 82.9% hit) | **35B-A3B** |
| Synthetic Bench Decode (`rs-vulkan`) | 38.5–50.9 tok/s | **49.6–57.6 tok/s** *(431 MB/tok)* | **80B-A3B** |
| Live 24-Prompt Eval Avg / Peak Decode | 36.50 / 45.06 tok/s | **39.81 / 51.73 tok/s** | **80B-A3B** |
| Speculative Peak (`suffix` code refactor) | **74.61 tok/s** | 37.64 tok/s | **35B-A3B** |
| **Mini Eval — Coding (`/12`)** | **11/12** | **11/12** | **Tie** |
| **Mini Eval — JSON Extraction (`/12`)** | **11/12** (`6/6` raw & schema) | 6/12 (`1/6` raw, `6/6` fenced, 1 math err) | **35B-A3B** |
| **Mini Eval — Bahasa Indonesia (`/12`)** | **11/12** | 10/12 *(IQ4_XS hallucination)* | **35B-A3B** |
| **Mini Eval — Reasoning (`/12`)** | **11/12** | **11/12** *(stray `拔掉` char in reason-03)* | **Tie** |
| **Mini Eval — GRAND TOTAL (`/48`)** | **44/48 (91.7%)** | **38/48 (79.2%)** | **35B-A3B (+6 pts)** |

---

## 4. Verdict
- **Winner for Daily Coding & General Use on 8 GB VRAM + 32 GB RAM:** **`Qwen3.6-35B-A3B-UD-IQ4_XS` (`44/48`, `74.61 tok/s` peak with `suffix`)**.
- **Key Takeaway:** On a 32 GB RAM + 8 GB VRAM PC, **a 35B MoE at 4-bit (`UD-IQ4_XS`) beats an 80B MoE squeezed to 2-bit (`UD-IQ2_M`)** on overall quality (`+6 pts`), raw JSON compliance (`6/6` vs `1/6`), headroom for IDE/browser (`-6.74 GiB` RAM), and speculative refactor speed (`74.61` vs `37.64 tok/s`). The 80B-A3B at 2-bit is surprisingly fast in raw decode (`39.81–57.6 tok/s`) and ties on pure Coding & Reasoning (`11/12`), proving `RustingStrata` can run 80B MoEs at ~40–55 tok/s on an RTX 4060 — but 2-bit quantization artifacts make it inferior to 35B@4-bit for daily reliability.

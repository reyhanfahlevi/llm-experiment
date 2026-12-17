# Executive Summary Report — Local Open-Weight LLM Experiments (`RTX 4060 8GB` + `32 GB DDR5-6200`)

> **Period**: 2026-12-02 – 2026-12-17  
> **Machine**: Windows 11 | AMD Ryzen 5 7600 (6C/12T) | NVIDIA GeForce RTX 4060 (`8,188 MiB` VRAM, `sm_89`, Driver `610.88`, CUDA `13.3`) | 32 GB DDR5-6200 MT/s (memtest stable) | NVMe SSD  
> **Engines**: `RustingStrata v1.7.0` (CUDA NVRTC 12.9 + Vulkan) & `llama.cpp` CUDA (`b12919` / `b12973`)

---

## 1. TL;DR — Best Configurations for RTX 4060 8GB + 32 GB RAM

| Use Case | Recommended Model & Engine | Key Flags | Measured Performance |
| :--- | :--- | :--- | :--- |
| **Daily Driver / Agentic Coding** | `Qwen4-35B-A3B` (`UD-IQ4_XS` + MTP) on `RustingStrata v1.7.0` CUDA | `--ctx 65536 --kv q4 --mtp 2 --spec-type ngram-map-k --vram-margin 750` + `-AntiLoop` | **67.8–74.1 tok/s** avg, **87.4 tok/s** peak (`93.9%–99.7%` spec accept) |
| **Ultra-Long Context (47K–85K+)** | `Qwen4-35B-A3B` (`UD-IQ4_XS` + MTP) on `RustingStrata v1.7.0` CUDA | `--ctx 65536 --kv q8` *(for 47K NIAH)* or `--ctx 131072 --kv q4` *(for 128K)* | **4/4 (100%)** NIAH @ 47.3K (`33.0 tok/s` `q8`); **49–71 tok/s** up to 85.9K ctx in 128K mode |
| **Strict JSON Schema (0% Penalty)** | `Qwen3.5-9B-IQ4_XS` on `llama-server` CUDA | `-ngl 99 -fa 1 --jinja` + `response_format: json_schema` | **100%** raw & schema valid (**47.79 tok/s**, TTFT `0.25s`) |
| **Local Vision (VLM)** | `Qwen3.5-9B-IQ4_XS` + `mmproj-F16` on `llama-server` CUDA | `--ctx 4096` (`7,193 MiB` live VRAM) | **4/4 PASS (100%)** @ **42.01 tok/s** (TTFT `0.84s`) |
| **Safe Local Gateway** | Rust `llm-router` (`axum` + `ort` INT8 + `guardrail.rs`) | `GUARDRAIL_MODE=block`, `AUTO_SWITCH_PROFILE=true` | **5.37 ms** semantic cache HIT (**350.7x** speedup), **11-rule** command guardrail (**13/13** tests) |

---

## 2. Model & Architecture Comparison (Experiments 01–03 & 07)

### A. Full-VRAM 7B–9B vs MoE Offload 35B-A3B vs 80B-A3B (24-Prompt Mini Eval)

| Model | Quant & Size | Engine / Backend | Avg TTFT | Avg Decode | Raw JSON | Mini Eval (`/48`) | Verdict |
| :--- | :--- | :--- | ---: | ---: | :---: | :---: | :--- |
| `Qwen2.5-Coder-7B` | `Q4_K_M` (`4.36 GiB`) | `llama-cuda` | **0.089s** | **48.98 tok/s** | 2/6 | 19/48 (39.6%) | Fast baseline; needs GBNF for JSON |
| `Qwen3.5-9B` | `Q4_K_M` (`5.23 GiB`) | `rs-vulkan` | 1.300s | 41.55 tok/s | 6/6 | 30/48 (62.5%) | Superseded by `IQ4_XS` |
| `Qwen3.5-9B` | `IQ4_XS` (`4.81 GiB`) | `rs-vulkan` / `llama-cuda` | 0.915s | 44.90 tok/s | **6/6** | 34/48 (70.8%) | **Best full-VRAM 9B** (`-939 MB` VRAM, `+17–22%` speed vs `Q4_K_M`) |
| `Qwen3-Coder-Next-80B-A3B` | `UD-IQ2_M` (`23.25 GiB`) | `rs-vulkan` | — | 39.81 tok/s *(peak 51.7)* | 1/6 | 38/48 (79.2%) | 2-bit hurts JSON fidelity; tight on 32 GB RAM |
| `Qwen3.6-35B-A3B` | `UD-IQ4_XS` (`16.51 GiB`) | `rs-vulkan` | 4.960s | 36.50 tok/s *(peak 74.6 suffix)* | **6/6** | 44/48 (91.7%) | Beats 80B @ 2-bit on accuracy, RAM, and peak refactor speed |
| **`Qwen4-35B-A3B`** | **`UD-IQ4_XS` (`29.83 GiB`)** | **`llama-cuda` / `rs 1.7 CUDA`** | **2.376s** | **38.25–74.1 tok/s** *(peak 87.4)* | **6/6** *(constrained)* | **45–48/48 (93.8–100%)** | **Overall winner** (`gsm8k` **90.0%**, `ifeval` **84.44%**) |

### B. Long-Context 64K CUDA NIAH (`Qwen4-35B-A3B`, `47,298` Prompt Tokens, `MTP=2`, `AntiLoop`)

| KV Cache (`ctx=65536`) | Recall Score | KV VRAM | GPU Resident Experts | Avg TTFT | Avg Decode | Peak Decode |
| :--- | :---: | :---: | :---: | ---: | ---: | ---: |
| `q4` | **4/4 (100%)** | `360 MB` | `1,435 / 10,496` (`2,347 MB`) | `127.26 s` | `22.47 tok/s` | `27.67 tok/s` |
| **`q8`** | **4/4 (100%)** | `680 MB` | `1,219 / 10,496` (`1,994 MB`) | **`56.18 s`** *(2.26× faster)* | **`32.99 tok/s`** *(+46.8%)* | **`36.50 tok/s`** |

> **Insight**: At ~47K token depth, `kv=q8` outperforms `kv=q4` by **+46.8% decode** and **2.26× TTFT** because avoiding 4-bit KV dequantization during long-context attention outweighs the 216 fewer experts resident in VRAM.

---

## 3. Fine-Tuning (QLoRA 4-bit) & Local VLM (Experiments 04–05)

- **QLoRA SRE Classifier (`Qwen2.5-1.5B-Instruct`, NF4 4-bit, `2,874 MB` Peak VRAM, `70.5 MB` adapter)**:
  - **v1 (`160` SRE examples)**: `raw_json` & `runbook_id` `0/20 → 20/20`, but `all_fields_exact = 12/20 (60%)` and mild catastrophic forgetting on general Indonesian Q&A.
  - **v2 (`200` diverse SRE + `56` general ID/coding replay, `205.87s`)**: `exact_sla` **`20/20 (100%)`**, **`all_fields_exact = 18/20 (90.0%)`** (+30 pp on identical 20 held-out tests), and **general Indonesian retention fully restored**.
- **Local VLM (`Qwen3.5-9B-IQ4_XS` + `mmproj-F16`)**: **4/4 PASS** (Indonesian invoice OCR→JSON, dark-mode Grafana metrics, architecture diagram, Rust `E0382` error screenshot) at **42.01 tok/s** inside `7,193 MiB` VRAM.

---

## 4. Systems & Safety Engineering — Rust `llm-router` (Experiment 06)

- **Semantic Cache (`ort` + `multilingual-e5-small` INT8)**: `2.5–2.85 ms` CPU embedding, **`5.37 ms`** paraphrase HIT (**350.7×** speedup), **Numerical Guard** prevents false cache hits when numbers differ (`sim=0.9850` bypassed cleanly).
- **Auto Expert Profile Switching**: Classifies prompts (`coding-backend`, `coding-web`, `sre-devops`, `reasoning-arch`, `general-id`) and hot-reloads the 41-layer `.f32` VRAM expert profile (`+73%` decode, `4.5×` prefill vs wrong domain).
- **Defensive Command Guardrail (`guardrail.rs`)**: Inspects both `content` and `tool_calls` arguments against **11 dangerous command patterns** (`rm -rf /`, `curl | bash`, `iwr | iex`, encoded PowerShell, reverse shells, destructive SQL, etc.), blocks & strips unsafe `tool_calls` with `finish_reason: content_filter` without caching them. **13/13** Rust unit tests + **6/6** E2E tests PASS.

---

## 5. Autonomous Agentic App Creation & QA (`64K` & `128K` Context — Experiments 08–09)

| Trial | Model & Context | Turns | Max Context | Peak Speed | Guardrail | Pure LLM Outcome |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Python Task API + SQLite** | `Qwen4-35B-A3B` (`64K` CUDA) | `14` | `8,532` tok | **`65.40 tok/s`** | `14/14` PASS | **17 / 17 `unittest` PASS** (`app.py`, `test_app.py`, `README.md`) |
| **Go + `fluxo` Compact API** | `Qwen4-35B-A3B` (`64K` CUDA) | `12` | `9,184` tok | **`52.59 tok/s`** | `12/12` PASS | **10 / 10 `go test` PASS** |
| **Go + `fluxo` Full App + Deep 128K Stress** | `Qwen4-35B-A3B` (`128K` CUDA) | `28 + 12` | **`85,886` tok** | **`71.44 tok/s`** *(15K)* / **`53.3 tok/s`** *(74K)* | `40/40` PASS | 17 Go files (Projects, Issues, Milestones, Webhooks/HMAC, Comments, SSE, Metrics, Export) |
| **Go + `fluxo` Pure Qwen4 QA + Swagger Refactor** | `Qwen4-35B-A3B` (`128K` CUDA) | `24 + 16 + 16` | `40,751` tok | **`64.64 tok/s`** | `56/56` PASS | Self-fixed Gin wildcard & CSV (**24/25 PASS**); after ungrouping routes for `/docs` Swagger + SSE **PASS** (`20/25`, auth middleware & CSV regressions noted honestly) |
| **Go + `fluxo` Dark-Mode Web Frontend** | `Qwen4-35B-A3B` (`128K` CUDA) | `14` | `26,638` tok | **`52.66 tok/s`** | `14/14` PASS | Generated `index.html`, `style.css`, `app.js` (`15.3K` tok), mounted at `/ui/`, `go build` **PASS**, **5/5** live HTTP `200` |
| **Heretic-v3 `v1.8.5` 128K + Real `pi` CLI (`v0.73.1`)** | `Qwen4-35B-A3B-Heretic-v3` (`128K` CUDA) | `18` reqs (`~2m55s` warm) | `26K+` tok | **`72.62` avg / `83.1 tok/s` peak** *(+19.9% vs `v1.7.0`, spec **94.3%**)* | `100%` PASS | **22 / 22 `go test` PASS** + Dark-Mode FE (`/ui/`) + `go build` PASS |
| **Base Qwen4 `v1.8.5` 128K + Real `pi` CLI (`v0.73.1`)** | `Qwen4-35B-A3B` (`128K` CUDA) | `20` reqs (`3m30s`) | `28K+` tok | **`64.45` avg / `74.4 tok/s` peak** *(+18.0% vs `v1.7.0`, spec **80.8%**)* | `100%` PASS | **22 / 22 `go test` PASS** + Dark-Mode FE (`/ui/`) + `go build` PASS (`10,925` tok) |
| **Heretic-v3 `v1.7.0` 128K + Real `pi` CLI (`v0.73.1`)** | `Qwen4-35B-A3B-Heretic-v3` (`128K` CUDA) | `15` reqs (`2m56s`, no cap) | `26,537` tok | **`60.56` avg / `76.5 tok/s` peak** *(spec accept **93.6%**)* | `100%` PASS | **22 / 22 `go test` PASS** + Dark-Mode FE (`/ui/`) + `go build` PASS |
| **Base Qwen4 `v1.7.0` 128K + Real `pi` CLI (`v0.73.1`)** | `Qwen4-35B-A3B` (`128K` CUDA) | `16` reqs (`3m58s`, no cap) | `28K+` tok | **`54.62` avg / `71.7 tok/s` peak** *(spec accept **81.0%**)* | `100%` PASS | **22 / 22 `go test` PASS** + Dark-Mode FE (`/ui/`) + `go build` PASS (`10,904` vs `9,165` tok) |
| **Heretic-v3 Production Session (Pi + 9Router)** | `Qwen4-35B-A3B-Heretic-v3` (`64K` CUDA) | `607` reqs | `64,070` tok | **`87.4 tok/s`** | — | **67.8–74.1 tok/s** avg across `378,933` generated tokens, zero loops with `-AntiLoop` |

---

## 6. Key Lessons Learned
1. **Dynamic VRAM Expert Caching (`RustingStrata`)** turns an 8GB GPU + 32GB DDR5-6200 PC into a **50–80+ tok/s** 35B-A3B MoE workstation.
2. **4-bit 35B MoE (`UD-IQ4_XS`) beats 2-bit 80B MoE (`UD-IQ2_M`)** on real-world accuracy, JSON compliance, and RAM headroom.
3. **64K is the speed sweet spot** (`1,435` experts on GPU), while **128K works reliably without VRAM spill** (`1,137` experts on GPU, ~`49–71 tok/s` up to `85.9K` context).
4. **22% general replay in QLoRA** eliminates catastrophic forgetting while boosting held-out exact-match accuracy (`60% → 90%`).
5. **Router-level guardrails** provide a clean, model-agnostic defense against dangerous LLM-generated shell commands and `tool_calls` with near-zero latency overhead.

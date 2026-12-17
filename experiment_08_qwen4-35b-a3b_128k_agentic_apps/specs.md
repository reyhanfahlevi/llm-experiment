# Experiment 08 — Autonomous Agentic App Creation & QA (`Qwen4-35B-A3B` CUDA `64K` & `128K`)

## Machine & Environment Specs
- **Host / OS**: Windows 11 (x86_64)
- **CPU**: AMD Ryzen 5 7600 (6C/12T, AM5)
- **GPU**: NVIDIA GeForce RTX 4060 (8,188 MiB VRAM, sm_89, Driver 610.88, CUDA 13.3)
- **RAM**: 32 GB DDR5-6200 MT/s (OC from 6000 MT/s, memtest stable, UCLK=MCLK 1:1)
- **NVIDIA Sysmem Fallback**: Prefer No Sysmem Fallback
- **Model Storage**: Local NVMe SSD (D:\LLM / D:\Project\llm-experiments\models)

## Experiment Config & Summary
- **Model**: `Qwen4-35B-A3B-UD-IQ4_XS` + `mtp-Qwen4-35B-A3B-Q4_K_M` via `llm-router` (`GUARDRAIL_MODE=block`) → `RustingStrata v1.7.0` CUDA (`--ctx 131072 --kv q4 --mtp 2 --anti-loop`)
- **Objective**: Test end-to-end autonomous coding (`write`, `read`, `edit`, `bash`) creating real runnable applications, unit/E2E QA test suites, and a web frontend from scratch.

## LLM-Generated Applications (`results/`)
1. **`results/python_task_tracker/`**: Python stdlib REST API + SQLite + `unittest` (**17 / 17 PASS**, `14` turns, peak **`65.40 tok/s`**, `14/14` guardrail PASS).
2. **`results/go_fluxo_issue_tracker/`**: Full-stack Go REST API built with [`github.com/leviantech/fluxo`](https://github.com/leviantech/fluxo) v0.4.0 (Projects, Issues, Milestones, Webhooks/HMAC, Comments, SSE Streaming, Metrics, Export, Swagger `/docs`, + Dark-Mode Vanilla Web Frontend mounted at `/ui/`).
   - Compact CRUD trial: **10 / 10 PASS** (`12` turns, peak **`52.59 tok/s`**).
   - Full 128K stress trial: reached **`85,886` prompt tokens** at **`49.4–71.4 tok/s`** (`0` VRAM spill, `100%` guardrail PASS).
   - Pure Qwen4 Autonomous QA (`qa_e2e_test.go`): **24 / 25 PASS** after self-fixing Gin wildcard & CSV bugs; after refactoring to `app.GET/POST` for `/docs`, Swagger & SSE **PASS** (`20/25`, minor auth middleware & CSV regressions documented honestly).
   - Pure Qwen4 Frontend Builder: generated `index.html`, `style.css`, `app.js` (`15.3K` tokens @ **`50.4–52.7 tok/s`**), mounted at `/ui/`, `go build` **PASS**, all 5 live HTTP endpoints (`/health`, `/docs`, `/ui/`, `/ui/style.css`, `/ui/app.js`) return **HTTP 200**.

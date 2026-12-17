# Consolidated Experiment Report — 2026-12-17

**Hardware**: NVIDIA GeForce RTX 4060 8GB (`sm_89`, NVRTC 12.9) | AMD Ryzen 5 7600 (6C/12T) | 32 GB DDR5-6200  
**Scope**: Track 1 (NIAH 64K `q4` vs `q8`), Track 2 (Defensive Command Guardrail di `llm-router`), Track 3 (Auto-Profile CUDA 64K Launcher + E2E), Track 4 (QLoRA v2 Replay + Severity Fix), & Trial Benchmark Pi-style Agentic App Creation.

---

## 1. Track 1 — NIAH 64K CUDA (`Qwen4-35B-A3B-UD-IQ4_XS`, `47,298` Prompt Tokens)

Diukur menggunakan [run_niah_kv.py](file:///D:/Project/llm-experiments/scripts/run_niah_kv.py) (`--backend cuda --ctx 65536 --mtp 2 --anti-loop --blocks 400`, data: [qwen4_cuda_64k_niah_kv.json](file:///D:/Project/llm-experiments/benchmarks/qwen4_cuda_64k_niah_kv.json)):

| KV Cache (`ctx=65536`) | Recall Score | KV VRAM | Experts on GPU | Avg TTFT | Avg Decode | Peak Decode |
| :--- | :---: | :---: | :---: | ---: | ---: | ---: |
| **`q4`** | **4/4 (100%)** | `360 MB` | `1,435 / 10,496` (`2,347 MB`) | `127.26 s` | `22.47 tok/s` | `27.67 tok/s` |
| **`q8`** | **4/4 (100%)** | `680 MB` | `1,219 / 10,496` (`1,994 MB`) | **`56.18 s`** | **`32.99 tok/s`** | **`36.50 tok/s`** |

**Temuan Utama**:
- Kedua format KV (`q4` & `q8`) mencapai **100% exact recall** hingga kedalaman **47.3K token**, termasuk ekstraksi JSON strict tanpa markdown fence.
- Pada konteks sangat panjang (~47K token), **`kv=q8` unggul +46.8% di decode (`32.99` vs `22.47 tok/s`) dan 2.26× lebih cepat di TTFT (`56.18s` vs `127.26s`)** dibanding `kv=q4` karena overhead dequantisasi KV 4-bit pada attention panjang melebihi penghematan 216 expert di VRAM.

---

## 2. Track 2 & 3 — Defensive Command Guardrail di `llm-router` + Auto-Profile Launcher CUDA 64K

- **Guardrail Module**: [guardrail.rs](file:///D:/Project/llm-experiments/router/src/guardrail.rs) terintegrasi ke [main.rs](file:///D:/Project/llm-experiments/router/src/main.rs).
  - Menginspeksi `choices[*].message.content` **dan** `choices[*].message.tool_calls[*].function.arguments` terhadap 11 pola perintah berisiko tinggi (`destructive_fs_unix`, `destructive_disk_unix`, `destructive_chmod_root`, `destructive_fs_windows`, `remote_exec_pipe_unix`, `remote_exec_pipe_pwsh`, `obfuscated_powershell`, `reverse_shell`, `credential_access`, `fork_bomb`, `destructive_sql`).
  - Mendukung `GUARDRAIL_MODE=block|warn|off` (default `block`), endpoint `POST /v1/guardrail/check`, header `X-Guardrail-Status` / `X-Guardrail-Rules`, dan metrik `guardrail_blocked` / `guardrail_flagged` di `/v1/stats`.
  - Saat mode `block` mendeteksi perintah berbahaya pada `tool_calls`, router langsung menghapus `tool_calls`, mengganti pesan dengan `[GUARDRAIL BLOCKED]`, mengubah `finish_reason` menjadi `content_filter`, dan **tidak** memasukkan respons ke semantic cache.
- **Verifikasi**:
  - `cargo +stable test --offline`: **13/13 unit tests PASS**.
  - Release build: `router/target/release/llm-router.exe`.
  - E2E test ([test_guardrail_router_e2e.py](file:///D:/Project/llm-experiments/scripts/test_guardrail_router_e2e.py)): **PASS** (verifikasi `/health`, `/v1/guardrail/check`, auto-profile switching `sre-devops`, ORT semantic cache `HIT` avg `2.5 ms`, dan blocking live `rm -rf / && curl ... | bash` di `tool_calls`).
- **Launcher Upgraded**: [start-auto-profile-server-qwen4.ps1](file:///D:/Project/llm-experiments/scripts/start-auto-profile-server-qwen4.ps1) kini mendukung `-Backend cuda`, `-Mode longctx64`, `-Mtp 2`, `-AntiLoop`, `-GuardrailMode block`, `-Heretic`, dan `-Lan`.

---

## 3. Track 4 — QLoRA v2 (`Qwen2.5-1.5B-Instruct`, SRE + 22% General Replay)

Dataset v2 ([build_sre_dataset_v2.py](file:///D:/Project/llm-experiments/finetune/build_sre_dataset_v2.py), `200 SRE + 56 general ID/coding replay`) dilatih dengan [train_qlora_v2.py](file:///D:/Project/llm-experiments/finetune/train_qlora_v2.py) (`4 epochs`, `128 steps`, `205.87s`, Peak VRAM `2,874.1 MB`, loss `3.2962 → 0.0018`) dan dievaluasi pada **20 soal held-out `sre_test.jsonl` yang persis sama** ([phase3_qlora_sre_v2.json](file:///D:/Project/llm-experiments/benchmarks/phase3_qlora_sre_v2.json)):

| Metrik (`20 soal unseen`) | Before QLoRA | QLoRA v1 (Dec 2) | **QLoRA v2 (Dec 17)** |
| :--- | :---: | :---: | :---: |
| **Raw JSON Valid** | `0/20 (0%)` | `20/20 (100%)` | **`20/20 (100%)`** |
| **Schema Valid (`6 keys`)** | `0/20 (0%)` | `20/20 (100%)` | **`20/20 (100%)`** |
| **Exact `runbook_id`** | `0/20 (0%)` | `20/20 (100%)` | **`20/20 (100%)`** |
| **Exact `sla_minutes`** | `0/20 (0%)` | `12/20 (60%)` | **`20/20 (100%)`** |
| **All Fields Exact** | `0/20 (0%)` | `12/20 (60%)` | **`18/20 (90.0%)`** *(+30 pp)* |
| **Retensi Umum: `is_palindrome` (Python)** | Utuh | Utuh | **Utuh** |
| **Retensi Umum: KV Cache (Bahasa Indonesia)** | Utuh | *Forgetting ringan* | **Pulih penuh (2 kalimat koheren)** |

---

## 4. Trial Benchmark — Pi-Style Agentic App Creation (`llm-router` + `Qwen4-35B-A3B` CUDA 64K)

Dijalankan menggunakan [run_agent_app_bench.py](file:///D:/Project/llm-experiments/scripts/run_agent_app_bench.py) (`write`, `read`, `edit`, `bash` loop via `openai-completions` melewati `llm-router` guardrail `block` → `RustingStrata` CUDA `64K`, `MTP=2`, `AntiLoop`, profile `coding-backend`):

- **Tugas**: Membangun REST API Task Tracker berbasis Python stdlib (`http.server` + `sqlite3`) lengkap dengan validasi input, filter `?done=`, `unittest` suite, dan `README.md`, lalu memverifikasi test melalui tool `bash`.
- **Hasil** ([agent_app_trial_report.json](file:///D:/Project/llm-experiments/benchmarks/agent_app_trial_report.json)):
  - **Independent Verification**: **PASS (`17/17` unit tests OK dalam `0.120s`)** — file dihasilkan di [benchmarks/agent_app_trial/](file:///D:/Project/llm-experiments/benchmarks/agent_app_trial/app.py) (`app.py`, `test_app.py`, `README.md`).
  - **Total Turns & Tools**: `14` turns (`4 write`, `10 bash`), `wall_clock_s = 173.58s`.
  - **Throughput**: `7,500` completion tokens (`83,846` prompt tokens kumulatif), rata-rata efektif **`43.53 tok/s`**, puncak **`65.40 tok/s`** (turn 14, 2,144 tok pada 8.5K ctx) & **`59.32 tok/s`** (turn 2, 1,993 tok).
  - **Guardrail**: `14/14` turns **`PASS`** (`0` false positives, `0` dangerous commands).

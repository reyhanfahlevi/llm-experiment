# Phase 3 — Fine-Tuning QLoRA 4-bit & Local VLM (8 GB VRAM) Summary

**Tanggal**: 2026-12-02  
**Hardware**: Windows | AMD Ryzen 5 7600 (6C/12T AM5) | 32 GB DDR5-6200 MT/s | NVIDIA RTX 4060 (`8188 MiB` VRAM, Driver `610.88`)

---

## 3.1 4-bit NF4 QLoRA Fine-Tuning (`Qwen2.5-1.5B-Instruct` Native Windows CUDA)

Melatih klasifier taksonomi insiden SRE internal Indonesia (5 kategori: `TEAM-INFRA`/`RB-REDIS-01`, `TEAM-DATA`/`RB-PG-02`, `TEAM-INFRA`/`RB-K8S-03`, `TEAM-PAY`/`RB-BILLING-04`, `TEAM-APP`/`RB-API-05`) di mana format JSON & ID runbook internal **tidak dijelaskan** di system prompt ([build_sre_dataset.py](file:///D:/Project/llm-experiments/finetune/build_sre_dataset.py), [train_qlora.py](file:///D:/Project/llm-experiments/finetune/train_qlora.py)).

* **Konfigurasi Training**: NF4 4-bit + double quantization (`bitsandbytes==0.50.2`, `bf16` compute), LoRA `r=16`, `alpha=32`, `dropout=0.05` pada seluruh modul attention + MLP (`18.464.768` / `907.081.216` parameter = **2.04%** trainable), *completion-only loss masking* (`labels=-100` di prompt), `3 epochs` (`60` optimizer steps, `PagedAdamW8bit`).
* **Resource & Loss**:
  * **Durasi training**: **`100.28 detik`** (`160 train` examples)
  * **Peak VRAM CUDA**: **`2870.2 MB`** *(aman di bawah 8 GB)*
  * **Ukuran Adapter LoRA**: **`70.49 MB`** ([adapters/qwen2.5-1.5b-sre-qlora](file:///D:/Project/llm-experiments/finetune/adapters/qwen2.5-1.5b-sre-qlora))
  * **Loss Curve**: `3.4948` (step 1) → `0.9321` (step 10) → `0.0928` (step 20) → `0.0253` (step 30) → `0.0121` (step 40) → `0.0103` (step 50) → **`0.0079`** (step 60)

### Hasil Evaluasi Held-Out Unseen (`20 soal`, `do_sample=False`)
| Metrik (`20 soal unseen`) | Before QLoRA | After QLoRA (`60 steps`) | Keterangan |
| :--- | :---: | :---: | :--- |
| **Raw JSON Valid** | `0 / 20 (0%)` | **`20 / 20 (100%)`** | Before selalu membungkus ` ```json ` |
| **Schema Valid (`6 keys`)** | `0 / 20 (0%)` | **`20 / 20 (100%)`** | Nama field internal dipelajari 100% |
| **Exact `route_team`** | `0 / 20 (0%)` | **`20 / 20 (100%)`** | Tepat 100% di data uji yang tidak pernah dilihat |
| **Exact `runbook_id`** | `0 / 20 (0%)` | **`20 / 20 (100%)`** | Mengingat `RB-REDIS-01` s/d `RB-API-05` 100% |
| **Exact `severity` + `sla_minutes` (`all_exact`)** | `0 / 20 (0%)` | **`12 / 20 (60%)`** | Kata `"WARNING"` pada template test menggeser sebagian severity |
| **Retensi Umum: Python `is_palindrome`** | Utuh | Utuh | Kemampuan coding dasar bertahan |
| **Retensi Umum: Jelaskan KV Cache (ID)** | Penjelasan lengkap | *Catastrophic Forgetting* ringan | Menjawab singkat ala ringkasan insiden (`"Kegagalan cache..."`) |

---

## 3.2 Local Vision-Language Model (`Qwen3.5-9B-IQ4_XS` + `mmproj-F16.gguf`)

Menguji 4 gambar PNG sintetis ([generate_test_images.py](file:///D:/Project/llm-experiments/vlm/generate_test_images.py)) lewat OpenAI multimodal API (`llama-server CUDA`, [run_vlm_bench.py](file:///D:/Project/llm-experiments/scripts/run_vlm_bench.py), data: [phase3_vlm_bench.json](file:///D:/Project/llm-experiments/benchmarks/phase3_vlm_bench.json)).  
**Footprint VRAM Live (`nvidia-smi`)**: `1203 MiB` (idle) → **`7193 MiB`** (`4.81 GiB` LLM + `875.6 MB` `mmproj-F16` + `ctx=4096` muat utuh di RTX 4060 `8188 MiB`).

| Test ID | Gambar & Skenario | Prompt Tokens | TTFT (Enc+Prefill) | Decode | Hasil |
| :--- | :--- | :---: | ---: | ---: | :---: |
| `vlm-01-invoice` | Invoice PT Nusantara Cloud (`INV-2026-409`, `Rp 2.886.000`) → JSON | 617 | 1.361s | 42.33 tok/s | **PASS** *(JSON 100% tepat)* |
| `vlm-02-grafana` | Dashboard Grafana dark-mode (`worker-api-03`, CPU `94%` @ `14:20`, 5xx `12.4%`) | 661 | 0.686s | 42.00 tok/s | **PASS** *(semua metrik akurat)* |
| `vlm-03-arch` | Flowchart arsitektur Router (`Axum`, `9B`, `35B-A3B`, `Semantic Cache ORT`) | 624 | 0.647s | 41.63 tok/s | **PASS** *(baca alur + relasi panah)* |
| `vlm-04-rust-err` | Terminal error Rust `E0382` (`src\router.rs:14`, `payload`, `clone()`) | 543 | 0.672s | 42.08 tok/s | **PASS** *(saran perbaikan idiomatik)* |
| **Rata-rata / Total** | — | **611** | **0.842s** | **42.01 tok/s** | **4 / 4 (100%)** |

# Phase 4 — Mini LLM Router/Gateway di Rust (`axum` + `ort` Semantic Cache)

**Tanggal**: 2026-12-02  
**Hardware**: Windows | AMD Ryzen 5 7600 (6C/12T AM5) | 32 GB DDR5-6200 MT/s | NVIDIA RTX 4060 (`8188 MiB` VRAM)  
**Toolchain & Stack**: Rust `1.100.1` (`x86_64-pc-windows-msvc`), `axum 0.7.5`, `tokio 1.39.3`, `reqwest 0.12.5` (`no_proxy`), `ort 2.0.0-rc.15` (`load-dynamic` + `onnxruntime.dll 1.32.0`), `tokenizers 0.21.4`, `Xenova/multilingual-e5-small` (`onnx/model_int8.onnx` `112.6 MB` + `tokenizer.json` `16.3 MB`).

---

## 4.1 Arsitektur & Komponen (`D:\Project\llm-experiments\router\`)

* **Binary**: [llm-router.exe](file:///D:/Project/llm-experiments/router/target/release/llm-router.exe) (`5.77 MiB`, release build dalam `8.93s`)
* **Modul**:
  * [router.rs](file:///D:/Project/llm-experiments/router/src/router.rs): Kebijakan routing *Fast vs Heavy* — otomatis mengarahkan `response_format` (`json_schema`) & tool calling pendek ke **Fast Path (`llama-server CUDA 9B`)** untuk menghindari penalti grammar 5x, serta prompt panjang (`>400` karakter) atau kata kunci kompleks (`architecture`, `refactor`, `proof`, `rust`, `sql`, dll.) ke **Heavy Path (`RustingStrata 35B-A3B`)**.
  * [embedder.rs](file:///D:/Project/llm-experiments/router/src/embedder.rs): ONNX Runtime (`ort`) 384-dim `multilingual-e5-small` INT8 di CPU dengan *attention-masked mean pooling* + normalisasi L2.
  * [cache.rs](file:///D:/Project/llm-experiments/router/src/cache.rs): **Semantic Cache** berbasis *cosine similarity* dilengkapi **Numerical Guard** (`regex \d+(?:[.,]\d+)*`) agar query mirip secara semantik tetapi berbeda angka (`1.000.000` vs `10.000.000`) **tidak pernah** mengembalikan jawaban cache yang salah.
  * [main.rs](file:///D:/Project/llm-experiments/router/src/main.rs): Gateway OpenAI-compatible (`/health`, `/v1/models`, `/v1/stats`, `/v1/route`, `/v1/chat/completions`) dengan header observabilitas `x-router-target`, `x-router-cache`, `x-router-similarity`, dan `x-router-embed-ms`.

---

## 4.2 Hasil Verifikasi (Unit Test + Live End-to-End Benchmark)

* **Unit Tests (`cargo +stable test`)**: **7 / 7 passed (`0.00s`)** — mencakup seluruh aturan routing, ekstraksi tanda tangan angka, hit semantic cache, dan bypass Numerical Guard.
* **Live E2E Benchmark** ([run_phase4_router_e2e.py](file:///D:/Project/llm-experiments/scripts/run_phase4_router_e2e.py) → [phase4_router_e2e.json](file:///D:/Project/llm-experiments/benchmarks/phase4_router_e2e.json), Fast Backend live `Qwen3.5-9B-IQ4_XS` di `llama-server CUDA :8081`):

| Pengujian E2E | Hasil | Latensi | Detail Kunci |
| :--- | :---: | ---: | :--- |
| `GET /health` | **PASS** | — | `ort/multilingual-e5-small-int8` siap (`dim=384`) |
| `POST /v1/route` *(5 skenario)* | **5 / 5 PASS** | `3.87–27.13 ms` | Embed ONNX `1.43–2.34 ms` (short) / `13.85 ms` (450 char) |
| **Cold Live Query** *(KV Cache ID)* | **PASS** | `1883.06 ms` | `x-router-cache: MISS`, `target=fast`, `embed=2.62 ms` |
| **Paraphrase Semantic Cache HIT** *(ID)* | **PASS** | **`5.37 ms`** | `x-router-cache: HIT`, `similarity=0.9520`, **350.7x lebih cepat!** |
| **Numerical Guard** (`1.000.000` vs `10.000.000`) | **PASS** | `2603.50 ms` | `similarity=0.9850` → **`BYPASS_NUMERIC_GUARD`** → jawab `1.100.000` (aman!) |
| **Constrained JSON via Router** | **PASS** | `1088.56 ms` | `target=fast`, JSON Schema `strict: true` **100% valid** |
| **Telemetry (`GET /v1/stats`)** | **PASS** | — | **`avg_embed_ms = 2.69 ms`**, `hits=1`, `misses=3`, `numeric_guard_bypasses=1` |

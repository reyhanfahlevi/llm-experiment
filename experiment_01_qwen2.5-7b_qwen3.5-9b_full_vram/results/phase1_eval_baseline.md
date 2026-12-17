# Phase 1.4 — Mini Eval Set Baseline (24 Soal)

**Tanggal**: 2026-12-02
**Eval Set**: [eval_set.jsonl](file:///D:/Project/llm-experiments/eval/eval_set.jsonl) — 24 soal (6 coding, 6 json_extraction, 6 bahasa_indonesia, 6 reasoning)
**Setting**: `temperature = 0.2`, `max_tokens = 1024`, `ctx = 4096`, `constrained = false`
**Rubrik Penilaian**: `0` = gagal/salah, `1` = parsial/minor bug/terpotong, `2` = lulus penuh (maks **12/kategori**, **48 total**).

---

## Ringkasan Perbandingan

| Metrik | `Qwen2.5-Coder-7B-Instruct` (`Q4_K_M`, `llama-cuda`) | `Qwen3.5-9B` (`Q4_K_M`, `rustingstrata-vulkan`, `thinking=off`) |
| :--- | :---: | :---: |
| **Completed** | 24/24 | 24/24 |
| **Avg TTFT (s)** | **0.089s** | 1.300s *(prompt #1 warmup 11.80s, warm ~0.73–1.11s)* |
| **Avg Decode (tok/s)** | **48.98 tok/s** | 41.55 tok/s |
| **Raw JSON Valid** | 2/6 | **6/6** |
| **Fenced JSON Valid** | 6/6 | **6/6** |
| **JSON Schema Valid** | 2/6 | **5/6** |
| **Coding (/12)** | **5 / 12** | 4 / 12 |
| **JSON Extraction (/12)** | 5 / 12 | **8 / 12** |
| **Bahasa Indonesia (/12)** | 6 / 12 | **12 / 12** |
| **Reasoning (/12)** | 3 / 12 | **6 / 12** |
| **Total Skor (/48)** | **19 / 48 (39.6%)** | **30 / 48 (62.5%)** |

---

## Catatan & Error Analysis Per Kategori

### 1. Coding (`7B`: 5/12 vs `9B`: 4/12)
- `code-01` (Go `MergeIntervals`): `7B` lupa copy slice sebelum sort (**1/2**); `9B` copy slice dengan benar tapi korup saat `append(result[:0], ...)` (**1/2**).
- `code-02` (Go `FetchFirst`): Keduanya gagal menangani cancel child context & return-first tanpa leak (**0/2** & **0/2**).
- `code-03` (Rust `TtlCache`): `7B` menambah param `ttl` di `new(ttl)` & assert terbalik (**1/2**); `9B` pakai `RwLock` rapi tapi membandingkan `Instant < &Instant` tanpa deref & terpotong `1024` token (**1/2**).
- `code-04` (PostgreSQL): `7B` pakai `RANK()` + scalar subquery (**1/2**); `9B` menulis `total_amount - RANK() OVER (...)` (**0/2**).
- `code-05` (Python `TokenBucket`): `7B` sempurna (**2/2**); `9B` pakai `@dataclass` sehingga `tokens`/`lock` harus dipassing saat init (**1/2**).
- `code-06` (Rust Axum): `7B` menulis `.contains(&[...][..])` yang tidak compile (**0/2**); `9B` valid struktur handler-nya (**1/2**).

### 2. JSON Extraction (`7B`: 5/12 vs `9B`: 8/12)
- `7B` membungkus 4 dari 6 output dalam markdown fence ```` ```json ```` sehingga raw `json.loads` gagal (**2/6** raw, **6/6** fenced) — membuktikan urgensi **Phase 2 Constrained Decoding**.
- `9B` **6/6** raw JSON tanpa fence dan **5/6** lolos JSON Schema (`json-04` gagal schema karena `cpu` ditulis object `{"model": ...}` alih-alih string).
- Keduanya sama-sama salah hitung PPN `json-05` (`7B`: `3111000`, `9B`: `2938000`, seharusnya `3441000`).

### 3. Bahasa Indonesia (`7B`: 6/12 vs `9B`: 12/12)
- `Qwen3.5-9B` unggul telak (**12/12**): paham bahasa gaul Indonesia (`id-03`), istilah teknis engineering (`id-06`), dan format instruksi ketat (`id-01` s/d `id-05`).
- `Qwen2.5-Coder-7B` mengalami halusinasi istilah di `id-01` ("bobot-kernell") dan terjemahan kaku di `id-06` ("kegagalan berantakan", "pengontrol arus").

### 4. Reasoning (`7B`: 3/12 vs `9B`: 6/12)
- `reason-01` & `reason-02`: `9B` sempurna menghitung margin VRAM (`394 MiB`) dan memory-bandwidth decode (`51.2 tok/s`), sedangkan `7B` lupa faktor `0.5 byte/param` (`76.29 tok/s`).
- `reason-03` (Sysmem Fallback): Keduanya gagal mengidentifikasi silent CUDA Sysmem Fallback.
- **Bottleneck `max_tokens=1024`**: `9B` terpotong batas `1024` token pada `reason-04`, `reason-05`, dan `reason-06` (tepat sebelum menulis angka akhir `88.71` di `reason-06`!). Untuk eval berikutnya pada model verbose/MoE, naikkan `max_tokens` ke `2048`.

---

## File Referensi
- [eval_llama-cuda_qwen2.5-coder-7b-q4km_20261202_133601.json](file:///D:/Project/llm-experiments/benchmarks/eval_llama-cuda_qwen2.5-coder-7b-q4km_20261202_133601.json)
- [eval_rustingstrata-vulkan_qwen3.5-9b-q4km-nothink_20261202_134121.json](file:///D:/Project/llm-experiments/benchmarks/eval_rustingstrata-vulkan_qwen3.5-9b-q4km-nothink_20261202_134121.json)

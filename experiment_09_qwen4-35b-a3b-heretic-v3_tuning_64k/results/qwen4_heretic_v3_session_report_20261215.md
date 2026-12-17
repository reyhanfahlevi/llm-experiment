# Tuning & Production Report — `Qwen4-35B-A3B-Uncensored-Heretic-v3` (`RustingStrata v1.7.0` CUDA 64K)

**Tanggal**: 2026-12-15  
**Hardware**: NVIDIA GeForce RTX 4060 8GB (`sm_89`) | AMD Ryzen 5 7600 (6C/12T) | 32 GB DDR5-6200  
**Model**: [`OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF`](https://huggingface.co/OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF) (`UD-IQ4_XS`, 2-part split)  
- Shard 1 (`19.11 GiB`): `Qwen4-35B-A3B-Uncensored-Heretic-v3-UD-IQ4_XS-00001-of-00002.gguf`  
- Shard 2 (`10.73 GiB`): Hardlink ke shard 2 Unsloth (SHA-256 `419b9385...` 100% bit-identical — hemat 10.73 GB)  
**MTP Draft**: `mtp-Qwen4-35B-A3B-Q4_K_M.gguf` (`1.20 GiB`)  
**Engine**: `RustingStrata v1.7.0` + NVRTC 12.9 (`--backend cuda`)  
**Client Diuji**: Built-in WebUI (`:8080`), 9Router, dan Pi Coding Agent (`openai-completions` direct LAN)

---

## 1. Konfigurasi Final Terbaik (Daily Driver / Agentic Coding)

```powershell
.\scripts\use-profile-qwen4.ps1 -Profile default -Mode longctx64 -Backend cuda -Mtp 2 -Lan -Heretic -AntiLoop
```

| Parameter | Nilai | Keterangan |
| :--- | :--- | :--- |
| **Backend** | `cuda` (`sm_89`, NVRTC 12.9) | Kernel ter-cache permanen; warm-up 512 tok cuma **2.7–3.8 s** |
| **Context & KV** | `--ctx 65536 --kv q4` | KV cache cuma **360 MB** untuk 64K token berkat arsitektur hybrid DeltaNet |
| **VRAM Allocation** | `3,974 MB` weights+state, `1,160 MB` prefill, **`1,435 / 10,496` experts** (`2,347 MB`) | Margin aman `--vram-margin 750` pada RTX 4060 8GB |
| **Speculative / MTP** | `--mtp 2` + `--spec-type ngram-map-k` | Avg accept rate **93.9%** pada workload coding agent |
| **Expert Profile** | `default.f32` (41-layer + MTP) | Seimbang untuk semua topik (tidak dikunci ke satu domain) |
| **Anti-Loop Sampling** | `--temp 0.3 --top-p 0.85 --top-k 20 --presence-penalty 1.0 --dry-multiplier 0.8 --force-sampling` | Mencegah repetition loop saat compaction panjang meski client kirim `temp=0` |
| **Network** | `--addr 0.0.0.0:8080` + `--allowed-hosts` otomatis | Akses LAN di `http://10.20.50.106:8080/` & API `/v1` |

---

## 2. Perbandingan Semua Konfigurasi yang Diuji (Real Session Logs)

Total produksi sesi hari ini: **607 requests**, **378,933 generated tokens**, mencapai kedalaman context hingga **64,070 token**.

| Konfigurasi | Reqs | Total Gen Tok | Max Prompt Ctx | Avg Decode | Max Req Decode | Peak (2s) | Max Prefill | Avg Spec Accept | Catatan Utama |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `LoRA` + Vulkan `8k` (`q8`, `mtp=2`) | 6 | 1,468 | 1,280 | 30.3 tok/s | 34.0 tok/s | 37.3 tok/s | 107.8 tok/s | 63.4% | 44 tensor dequant ke F32 (`792 MB`), GPU prefill turun ke `0 MB` |
| `Full GGUF` + Vulkan `8k` (`q8`, `mtp=2`) | 3 | 5,704 | 1,604 | 42.1 tok/s | 56.9 tok/s | 74.6 tok/s | 70.8 tok/s | 80.1% | GPU prefill `1,160 MB` balik; `1,742` experts di VRAM |
| `Full GGUF` + Vulkan `32k` (`q8`, `mtp=2`) | 2 | 2,378 | 835 | 33.6 tok/s | 35.8 tok/s | 45.8 tok/s | 138.7 tok/s | 60.5% | Profile `coding-backend` mismatch dengan chat umum (`1,547` experts) |
| `Full GGUF` + CUDA `32k` (`q8`, `mtp=1`) | 1 | 256 | 38 | 20.4 tok/s | 20.4 tok/s | 27.8 tok/s | 15.8 tok/s | 89.6% | Default uncalibrated `mtp=1` (terlalu konservatif) |
| `Full GGUF` + CUDA `32k` (`q8`, `mtp=2`) | 7 | 21,737 | 18,460 | 39.0 tok/s | 45.7 tok/s | 68.9 tok/s | 546.6 tok/s | 73.4% | Prefill 2–4× lebih cepat dari Vulkan; stabil hingga 21.6k ctx |
| **`Full GGUF` + CUDA `64k` (`q4`, `mtp=2`)** | **561** | **335,122** | **64,070** | **67.8 tok/s** | **87.4 tok/s** | **85.8 tok/s** | **1,339.2 tok/s** | **93.9%** | **Juara harian**: 561 req coding agent (Pi), sangat stabil sampai 64K ctx |
| **`Full GGUF` + CUDA `64k` + `AntiLoop`** | **27** | **12,268** | **49,377** | **74.1 tok/s** | **83.7 tok/s** | **87.4 tok/s** | **1,258.4 tok/s** | **99.7%** | Compaction `6,670 tok` selesai bersih (`finish=stop`), zero loop |

---

## 3. Temuan Teknis Utama

### A. Runtime `--lora` (190 MB) vs Full Requantized GGUF (`UD-IQ4_XS`)
- Di RustingStrata, runtime `--lora` men-dequantize 44 tensor target ke **F32 (`792 MB as F32`)**, membuat bandwidth baca membengkak dan menggeser GPU prefill buffer dari `1,160 MB` menjadi **`0 MB`** (warm-up melambat `4.8s → 15.5s`, decode turun ke `~30 tok/s`).
- Versi **Full GGUF `UD-IQ4_XS`** sudah di-merge di BF16 dan di-requantize native dengan `imatrix` Unsloth sehingga **0 MB overhead F32**, GPU prefill `1,160 MB` penuh kembali, dan decode melonjak 2×+.

### B. CUDA (`sm_89`) vs Vulkan di RTX 4060 8GB
- **CUDA + `--mtp 2` menang telak** untuk penggunaan nyata:
  - Warm-up: **2.7–3.8 s** vs Vulkan `5.9 s`
  - Prefill: **546–1,339 tok/s** vs Vulkan `~70–139 tok/s`
  - Decode jangka panjang (agentic coding di 20k–64k ctx): **67.8–74.1 tok/s avg**, puncak **87.4 tok/s**
- **Vulkan** hanya unggul hemat ~115 MB VRAM (~71 experts lebih banyak di GPU), relevan hanya jika GPU 8GB berbagi beban berat dengan aplikasi lain.

### C. Efisiensi 64K Context (`--kv q4`)
- Menaikkan context dari `32,768` (`kv=q8`, `340 MB`) ke **`65,536` (`kv=q4`, `360 MB`)** hanya menambah **20 MB VRAM** (selisih cuma 41 experts di GPU: `1,476 → 1,435`) — memberikan ruang context 2× lebih luas nyaris tanpa penalti performa.

### D. `Heretic-v3` (`OS-Software`) vs `OpenUncensored`
- **Heretic-v3** memakai 2-stage **OT-Ridge + on-policy multi-token** yang hanya mengubah **44 tensor** (attention L18–39 & shared expert L27–39) dan **0 routed experts** → aman terhadap quantisasi 4-bit, kompatibel penuh dengan 41-layer expert profile & MTP (`93.9%` accept rate).
- **OpenUncensored** memakai directional ablation pada **78 tensor termasuk 256 routed experts** → lebih cocok untuk server BF16/vLLM, namun berisiko melemah saat di-quantize ke 4-bit.

---

## 4. Troubleshooting & Integrasi Agentic (9Router + Pi)

1. **`URL not allowed` / `DNS lookup failed` di 9Router**:
   - Disebabkan SSRF guard 9Router yang memblokir private IP (`127.0.0.1` / `10.x.x.x`) dan gagal resolve NetBIOS hostname Windows dari mesin lain.
2. **`unfinished tool call: write` (terpotong di tepat `4,096` token, `finish=length`)**:
   - Terjadi saat Pi menggunakan `"api": "openai-responses"` melalui 9Router (`10.20.50.245:20128`) yang membatasi `max_tokens: 4096`.
   - **Fix**: Hubungkan Pi langsung ke RustingStrata (`http://10.20.50.106:8080/v1`) dengan `"api": "openai-completions"`, `"contextWindow": 65536`, `"maxTokens": 16384`. Terbukti langsung lolos >4,096 token (compaction `6,670 tok` selesai normal `finish=stop`).
3. **Auto-Compact Repetition Loop & Agentic Tool-Call Loop**:
   - Pi mengirim greedy `temp=0, presence=0, dry=0` yang memicu repetition loop saat meringkas history panjang.
   - **Fix**: Tambah flag `-AntiLoop` di RustingStrata (`--temp 0.3 --top-p 0.85 --top-k 20 --presence-penalty 1.0 --dry-multiplier 0.8 --force-sampling`). Jika agen di Pi sudah terlanjur terjebak mengulang tool call gagal di history lama, hentikan (`Esc`) dan mulai sesi baru (`/new`).

---

## 5. File & Script Referensi
- Launcher script (updated dengan `-Lan`, `-Heretic`, `-Backend`, `-Mtp`, `-AntiLoop`, `longctx64`): [use-profile-qwen4.ps1](file:///D:/Project/llm-experiments/scripts/use-profile-qwen4.ps1)
- Model GGUF aktif: [Qwen4-35B-A3B-Uncensored-Heretic-v3-UD-IQ4_XS](file:///D:/Project/llm-experiments/models/Qwen4-35B-A3B-Uncensored-Heretic-v3-UD-IQ4_XS)
- Baseline tuning sebelumnya: [qwen4_rs17_tuned_summary.md](file:///D:/Project/llm-experiments/benchmarks/qwen4_rs17_tuned_summary.md)
- Perbandingan `llama.cpp` CUDA: [qwen4_35b_a3b_summary.md](file:///D:/Project/llm-experiments/benchmarks/qwen4_35b_a3b_summary.md)

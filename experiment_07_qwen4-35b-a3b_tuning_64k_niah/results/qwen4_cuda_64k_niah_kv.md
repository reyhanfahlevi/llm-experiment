# NIAH Report: `qwen4_cuda_64k_niah_kv`

- **Timestamp**: `2026-12-17T05:47:35.204982+00:00`
- **Model**: `D:\Project\llm-experiments\models\Qwen4-35B-A3B-UD-IQ4_XS\UD-IQ4_XS\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf`
- **Context**: `65536` | **Haystack Chars**: `144,542`

## KV Format Comparison

| KV | Score | KV VRAM (MB) | Avg TTFT (s) | Avg Decode (tok/s) | VRAM Plan |
| :---: | :---: | ---: | ---: | ---: | :--- |
| `q4` | **4/4** | 360 | 127.262 | **22.47** | `[12:47:43] GPU memory: 3974 MB for weights and state (KV 360 MB for 65536 tokens, prefill 1160 MB), 1435 of...` |
| `q8` | **4/4** | 680 | 56.182 | **32.99** | `[12:56:39] GPU memory: 4326 MB for weights and state (KV 680 MB for 65536 tokens, prefill 1160 MB), 1219 of...` |

### Probes (`kv=q4`)

| Probe ID | Pass | Prompt Tok | TTFT (s) | Decode (tok/s) | Response Snippet |
| :--- | :---: | ---: | ---: | ---: | :--- |
| `needle-1-quota` | PASS | 47285 | 83.471 | 27.67 | Berdasarkan dokumen, nilai **QUOTA_LIMIT_JAKARTA_7749 = 18450 req/min**, berlaku untuk ... |
| `needle-2-incident` | PASS | 47292 | 54.964 | 22.34 | Berdasarkan **LOG AUDIT DARURAT: INSIDEN-2026-K8S-091**:  - **Nama pod:** `worker-billi... |
| `needle-3-checksum` | PASS | 47274 | 264.769 | 13.14 | Berdasarkan dokumen, nilai persis **MIGRATION_CHECKSUM_V14** adalah:  `"9f84c2e1-b73a-4... |
| `needle-4-json` | PASS | 47298 | 105.843 | 26.74 | {"quota": 18450, "pod": "worker-billing-04", "checksum": "9f84c2e1-b73a-4410"} |

### Probes (`kv=q8`)

| Probe ID | Pass | Prompt Tok | TTFT (s) | Decode (tok/s) | Response Snippet |
| :--- | :---: | ---: | ---: | ---: | :--- |
| `needle-1-quota` | PASS | 47285 | 99.88 | 25.58 | **18450 req/min**, berlaku untuk klaster API eksternal. |
| `needle-2-incident` | PASS | 47292 | 42.161 | 35.0 | Berdasarkan **LOG AUDIT DARURAT: INSIDEN-2026-K8S-091**:  - **Nama pod:** `worker-billi... |
| `needle-3-checksum` | PASS | 47274 | 41.754 | 36.5 | Berdasarkan dokumen, nilai persis **MIGRATION_CHECKSUM_V14** adalah:  `"9f84c2e1-b73a-4... |
| `needle-4-json` | PASS | 47298 | 40.932 | 34.87 | {"quota": 18450, "pod": "worker-billing-04", "checksum": "9f84c2e1-b73a-4410"} |

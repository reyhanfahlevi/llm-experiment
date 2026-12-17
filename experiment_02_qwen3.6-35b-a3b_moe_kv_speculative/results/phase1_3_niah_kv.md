# NIAH Report: `phase1_3_niah_kv`

- **Timestamp**: `2026-12-02T08:55:32.818051+00:00`
- **Model**: `D:\Project\llm-experiments\models\Qwen3.6-35B-A3B-UD-IQ4_XS.gguf`
- **Context**: `16384` | **Haystack Chars**: `33,545`

## KV Format Comparison

| KV | Score | KV VRAM (MB) | Avg TTFT (s) | Avg Decode (tok/s) | VRAM Plan |
| :---: | :---: | ---: | ---: | ---: | :--- |
| `f16` | **4/4** | 320 | 37.607 | **29.69** | `[15:55:48] plan: weights+state+scratch 2880 MB (KV 320 MB for 16384 tokens, prefill 530 MB), expert slots 3...` |
| `q8` | **4/4** | 170 | 42.104 | **25.61** | `[15:58:46] plan: weights+state+scratch 2730 MB (KV 170 MB for 16384 tokens, prefill 530 MB), expert slots 3...` |
| `q4` | **4/4** | 90 | 38.416 | **30.41** | `[16:01:40] plan: weights+state+scratch 2650 MB (KV 90 MB for 16384 tokens, prefill 530 MB), expert slots 37...` |

### Probes (`kv=f16`)

| Probe ID | Pass | Prompt Tok | TTFT (s) | Decode (tok/s) | Response Snippet |
| :--- | :---: | ---: | ---: | ---: | :--- |
| `needle-1-quota` | PASS | 11051 | 81.683 | 26.19 | 18450 |
| `needle-2-incident` | PASS | 11058 | 22.774 | 31.63 | Berdasarkan catatan log audit darurat dalam arsip:  *   **Nama Pod:** worker-billing-04... |
| `needle-3-checksum` | PASS | 11040 | 23.033 | 32.17 | "9f84c2e1-b73a-4410" |
| `needle-4-json` | PASS | 11064 | 22.938 | 28.76 | {"quota": 18450, "pod": "worker-billing-04", "checksum": "9f84c2e1-b73a-4410"} |

### Probes (`kv=q8`)

| Probe ID | Pass | Prompt Tok | TTFT (s) | Decode (tok/s) | Response Snippet |
| :--- | :---: | ---: | ---: | ---: | :--- |
| `needle-1-quota` | PASS | 11051 | 91.529 | 22.43 | 18450 |
| `needle-2-incident` | PASS | 11058 | 25.468 | 28.44 | Berdasarkan catatan log audit darurat dalam arsip:  *   **Nama Pod:** `worker-billing-0... |
| `needle-3-checksum` | PASS | 11040 | 25.881 | 28.51 | "9f84c2e1-b73a-4410" |
| `needle-4-json` | PASS | 11064 | 25.539 | 23.07 | {"quota": 18450, "pod": "worker-billing-04", "checksum": "9f84c2e1-b73a-4410"} |

### Probes (`kv=q4`)

| Probe ID | Pass | Prompt Tok | TTFT (s) | Decode (tok/s) | Response Snippet |
| :--- | :---: | ---: | ---: | ---: | :--- |
| `needle-1-quota` | PASS | 11051 | 82.612 | 27.31 | 18450 |
| `needle-2-incident` | PASS | 11058 | 24.194 | 32.29 | Berdasarkan catatan log audit darurat dalam arsip:  *   **Nama Pod:** `worker-billing-0... |
| `needle-3-checksum` | PASS | 11040 | 23.437 | 32.37 | "9f84c2e1-b73a-4410" |
| `needle-4-json` | PASS | 11064 | 23.422 | 29.65 | {"quota": 18450, "pod": "worker-billing-04", "checksum": "9f84c2e1-b73a-4410"} |

# QLoRA Report: `phase3_qlora_sre_v1`

| Field | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-02T09:59:46.834409+00:00` |
| `quantization` | `NF4 4-bit + double quant + bf16 compute` |
| `train_examples` | `160` |
| `test_examples` | `20` |
| `trainable_params` | `18464768` |
| `trainable_pct` | `2.04` |
| `epochs` | `3` |
| `optimizer_steps` | `60` |
| `train_time_s` | `100.28` |
| `peak_vram_mb` | `2870.2` |
| `adapter_size_mb` | `70.49` |

## Loss Curve

| Step | Epoch | Loss |
| ---: | ---: | ---: |
| 1 | 1 | `3.4948` |
| 10 | 1 | `0.9321` |
| 20 | 1 | `0.0928` |
| 30 | 2 | `0.0253` |
| 40 | 2 | `0.0121` |
| 50 | 3 | `0.0103` |
| 60 | 3 | `0.0079` |

## Evaluation (BEFORE)

| Metric | Score |
| :--- | :---: |
| Raw JSON Valid | `0/20` |
| Schema Valid | `0/20` |
| Exact `route_team` | `0/20` |
| Exact `runbook_id` | `0/20` |
| Exact `sla_minutes` | `0/20` |
| **All Fields Exact** | **`0/20` (0.0%)** |

### General Retention Checks

- **`ret-python`**: ```python def is_palindrome(s: str) -> bool:     return s == s[::-1] ```
- **`ret-kv-id`**: KV Cache (Key-Value Cache) adalah struktur data yang digunakan untuk menyimpan dan mengakses informasi dengan cara yang lebih efisien. Dalam konteks Learning Language Model (LLM), KV Cache dapat diartikan sebagai tempat penyimpanan data yang disimpan dalam ...

## Evaluation (AFTER)

| Metric | Score |
| :--- | :---: |
| Raw JSON Valid | `20/20` |
| Schema Valid | `20/20` |
| Exact `route_team` | `20/20` |
| Exact `runbook_id` | `20/20` |
| Exact `sla_minutes` | `12/20` |
| **All Fields Exact** | **`12/20` (60.0%)** |

### General Retention Checks

- **`ret-python`**: def is_palindrome(s: str) -> bool:     return s == s[::-1]
- **`ret-kv-id`**: Kegagalan cache, atau error query, atau kebocoran query.

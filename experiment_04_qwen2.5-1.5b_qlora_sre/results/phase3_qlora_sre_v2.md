# QLoRA Report: `phase3_qlora_sre_v2`

| Field | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-17T06:06:45.966306+00:00` |
| `version` | `v2-replay-diverse` |
| `quantization` | `NF4 4-bit + double quant + bf16 compute` |
| `train_examples` | `256` |
| `test_examples` | `20` |
| `trainable_params` | `18464768` |
| `trainable_pct` | `2.04` |
| `epochs` | `4` |
| `optimizer_steps` | `128` |
| `train_time_s` | `205.87` |
| `peak_vram_mb` | `2874.1` |
| `adapter_size_mb` | `70.49` |

## Loss Curve

| Step | Epoch | Loss |
| ---: | ---: | ---: |
| 1 | 1 | `3.2962` |
| 16 | 1 | `0.4779` |
| 32 | 1 | `0.2451` |
| 48 | 2 | `0.0908` |
| 64 | 2 | `0.0494` |
| 80 | 3 | `0.004` |
| 96 | 3 | `0.0027` |
| 112 | 4 | `0.0025` |
| 128 | 4 | `0.0018` |

## Evaluation (AFTER)

| Metric | Score |
| :--- | :---: |
| Raw JSON Valid | `20/20` |
| Schema Valid | `20/20` |
| Exact `route_team` | `18/20` |
| Exact `runbook_id` | `20/20` |
| Exact `sla_minutes` | `20/20` |
| **All Fields Exact** | **`18/20` (90.0%)** |

### General Retention Checks

- **`ret-python`**: ```python def is_palindrome(s: str) -> bool:     return s == s[::-1] ```
- **`ret-kv-id`**: KV Cache adalah mekanisme memori yang menyimpan hasil perhitungan sebelumnya di depan sistem untuk mengurangi latensi pertanyaan selanjutnya. Dengan menjaga beberapa kesetaraan output, sistem dapat meningkatkan ketahanannya terhadap gangguan jaringan dan lo...

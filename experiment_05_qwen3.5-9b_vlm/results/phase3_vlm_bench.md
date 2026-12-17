# Report: `phase3_vlm_bench`

## Metadata

| Key | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-02T10:00:32.148134+00:00` |
| `model` | `D:\Project\llm-experiments\models\Qwen3.5-9B-IQ4_XS.gguf` |
| `mmproj` | `D:\Project\llm-experiments\models\vlm\Qwen3.5-9B-mmproj-F16.gguf` |
| `vram_before_mb` | `1203` |
| `vram_loaded_mb` | `7193` |
| `score` | `4/4` |
| `avg_ttft_s` | `0.842` |
| `avg_decode_tok_s` | `42.01` |

## `results` (4 items)

| `id` | `passed` | `missing` | `ttft_s` | `total_s` | `prompt_tokens` | `completion_tokens` | `decode_tok_s` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| vlm-01-invoice | True | [] | 1.361 | 2.589 | 617 | 52 | 42.33 |
| vlm-02-grafana | True | [] | 0.686 | 2.448 | 661 | 74 | 42.0 |
| vlm-03-arch | True | [] | 0.647 | 9.871 | 624 | 384 | 41.63 |
| vlm-04-rust-err | True | [] | 0.672 | 9.797 | 543 | 384 | 42.08 |

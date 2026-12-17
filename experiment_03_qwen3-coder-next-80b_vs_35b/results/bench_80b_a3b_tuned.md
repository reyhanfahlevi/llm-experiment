# Report: `bench_80b_a3b_tuned`

## Metadata

| Key | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-02T11:43:08.836602+00:00` |
| `model` | `D:\Project\llm-experiments\models\Qwen3-Coder-Next-UD-IQ2_M.gguf` |
| `backend` | `vulkan` |
| `vram_margin` | `800` |

## `runs`

| Key | Value |
| :--- | :--- |
| `80b_base_q8` | `{'status': 'ok', 'avg_ttft_s': 10.159, 'avg_decode_tok_s': 37.19, 'peak_decode_tok_s': 40.41, 'prompts': [{'id': 'spe...` |
| `80b_base_q4_fastcpu` | `{'status': 'ok', 'avg_ttft_s': 11.574, 'avg_decode_tok_s': 36.8, 'peak_decode_tok_s': 39.41, 'prompts': [{'id': 'spec...` |
| `80b_ngram_q4_fastcpu` | `{'status': 'ok', 'avg_ttft_s': 10.601, 'avg_decode_tok_s': 38.31, 'peak_decode_tok_s': 40.86, 'prompts': [{'id': 'spe...` |
| `80b_suffix_q4_fastcpu` | `{'status': 'ok', 'avg_ttft_s': 9.996, 'avg_decode_tok_s': 33.9, 'peak_decode_tok_s': 37.64, 'prompts': [{'id': 'spec-...` |

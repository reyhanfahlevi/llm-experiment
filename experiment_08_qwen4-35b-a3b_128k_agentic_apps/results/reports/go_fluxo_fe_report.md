# Report: `go_fluxo_fe_report`

## Summary

| Field | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-17T07:38:42.839358+00:00` |
| `passed_build` | `True` |
| `total_turns` | `14` |
| `total_prompt_tokens` | `222053` |
| `total_completion_tokens` | `15415` |
| `wall_clock_s` | `332.28` |
| `tool_counts` | `{'read': 13, 'bash': 7, 'write': 4, 'edit': 1}` |

## Files Created

`app.js`, `index.html`, `style.css`

## Turn-by-Turn Telemetry

| Turn | Finish | Guardrail | Prompt Tok | Comp Tok | Elapsed (s) | Eff tok/s | Tools |
| ---: | :--- | :---: | ---: | ---: | ---: | ---: | :--- |
| 1 | `tool_calls` | `PASS` | 969 | 48 | 7.38 | **6.5** | `read, read` |
| 2 | `tool_calls` | `PASS` | 3,582 | 72 | 4.37 | **16.49** | `bash, bash` |
| 3 | `tool_calls` | `PASS` | 3,731 | 54 | 1.7 | **31.74** | `bash, bash` |
| 4 | `tool_calls` | `PASS` | 4,917 | 73 | 2.94 | **24.8** | `read, read, read` |
| 5 | `tool_calls` | `PASS` | 6,034 | 176 | 4.76 | **36.94** | `read, read, read, read, read, read, read` |
| 6 | `tool_calls` | `PASS` | 11,313 | 2,973 | 67.06 | **44.33** | `write` |
| 7 | `tool_calls` | `PASS` | 14,312 | 5,568 | 105.74 | **52.66** | `write` |
| 8 | `tool_calls` | `PASS` | 19,906 | 5,826 | 115.64 | **50.38** | `write` |
| 9 | `tool_calls` | `PASS` | 25,758 | 285 | 6.86 | **41.55** | `write` |
| 10 | `tool_calls` | `PASS` | 26,066 | 66 | 2.47 | **26.77** | `bash` |
| 11 | `tool_calls` | `PASS` | 26,175 | 99 | 2.98 | **33.19** | `edit` |
| 12 | `tool_calls` | `PASS` | 26,290 | 55 | 1.34 | **41.06** | `bash` |
| 13 | `tool_calls` | `PASS` | 26,362 | 39 | 1.27 | **30.74** | `read` |
| 14 | `tool_calls` | `PASS` | 26,638 | 81 | 3.14 | **25.8** | `bash` |

# Report: `go_fluxo_deep128k_report`

## Summary

| Field | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-17T06:51:18.136835+00:00` |
| `framework` | `github.com/leviantech/fluxo v0.4.0 (Deep 128K Stress)` |
| `backend_url` | `http://127.0.0.1:8080` |
| `guardrail_mode` | `block` |
| `guardrail_blocks` | `0` |
| `passed_independent_verification` | `False` |
| `max_prompt_tokens` | `85886` |
| `total_turns` | `12` |
| `total_prompt_tokens` | `959114` |
| `total_completion_tokens` | `17942` |
| `avg_eff_tok_s` | `39.64` |
| `wall_clock_s` | `452.7` |
| `tool_counts` | `{'write': 8, 'edit': 3}` |

## Files Created

`app.go`, `export.go`, `fluxo-trial.exe`, `go.mod`, `go.sum`, `handlers_comments.go`, `handlers_events.go`, `handlers_issues.go`, `handlers_milestones.go`, `handlers_projects.go`, `handlers_webhooks.go`, `main.go`, `metrics.go`, `middleware.go`, `models.go`, `store.go`, `store_test.go`

## Turn-by-Turn Telemetry

| Turn | Finish | Guardrail | Prompt Tok | Comp Tok | Elapsed (s) | Eff tok/s | Tools |
| ---: | :--- | :---: | ---: | ---: | ---: | ---: | :--- |
| 1 | `tool_calls` | `PASS` | 71,790 | 2,423 | 133.36 | **18.17** | `write` |
| 2 | `tool_calls` | `PASS` | 74,237 | 3,732 | 69.96 | **53.34** | `write` |
| 3 | `tool_calls` | `PASS` | 77,994 | 889 | 20.5 | **43.36** | `write` |
| 4 | `tool_calls` | `PASS` | 78,910 | 804 | 18.12 | **44.38** | `write` |
| 5 | `tool_calls` | `PASS` | 79,740 | 737 | 17.79 | **41.42** | `write` |
| 6 | `tool_calls` | `PASS` | 80,501 | 1,055 | 24.61 | **42.88** | `write` |
| 7 | `tool_calls` | `PASS` | 81,580 | 286 | 6.84 | **41.82** | `edit` |
| 8 | `tool_calls` | `PASS` | 81,883 | 114 | 2.91 | **39.2** | `edit` |
| 9 | `tool_calls` | `PASS` | 82,014 | 123 | 3.21 | **38.27** | `edit` |
| 10 | `tool_calls` | `PASS` | 82,154 | 248 | 5.55 | **44.67** | `write` |
| 11 | `tool_calls` | `PASS` | 82,425 | 3,435 | 66.92 | **51.33** | `write` |
| 12 | `length` | `PASS` | 85,886 | 4,096 | 82.88 | **49.42** | `—` |

## Verification Output

```text
FAIL	fluxo-trial [build failed]
FAIL

# fluxo-trial [fluxo-trial.test]
.\export.go:11:2: "github.com/leviantech/fluxo" imported and not used
.\export.go:116:2: declared and not used: project
.\app.go:4:2: "github.com/gin-gonic/gin" imported and not used
```

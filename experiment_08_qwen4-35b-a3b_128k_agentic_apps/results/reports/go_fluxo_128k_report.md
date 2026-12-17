# Report: `go_fluxo_128k_report`

## Summary

| Field | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-17T06:40:37.803687+00:00` |
| `framework` | `github.com/leviantech/fluxo v0.4.0` |
| `backend_url` | `http://127.0.0.1:8080` |
| `guardrail_mode` | `block` |
| `guardrail_blocks` | `0` |
| `passed_independent_verification` | `True` |
| `total_turns` | `28` |
| `total_prompt_tokens` | `323509` |
| `total_completion_tokens` | `15402` |
| `avg_eff_tok_s` | `54.01` |
| `wall_clock_s` | `294.23` |
| `tool_counts` | `{'write': 17, 'read': 1, 'bash': 10}` |

## Files Created

`app.go`, `fluxo-trial.exe`, `go.mod`, `go.sum`, `handlers_comments.go`, `handlers_events.go`, `handlers_issues.go`, `handlers_projects.go`, `main.go`, `middleware.go`, `models.go`, `store.go`, `store_test.go`

## Turn-by-Turn Telemetry

| Turn | Finish | Guardrail | Prompt Tok | Comp Tok | Elapsed (s) | Eff tok/s | Tools |
| ---: | :--- | :---: | ---: | ---: | ---: | ---: | :--- |
| 1 | `tool_calls` | `PASS` | 1,974 | 1,542 | 38.24 | **40.33** | `write` |
| 2 | `tool_calls` | `PASS` | 3,540 | 2,340 | 41.92 | **55.81** | `write` |
| 3 | `tool_calls` | `PASS` | 5,904 | 252 | 5.3 | **47.57** | `write` |
| 4 | `tool_calls` | `PASS` | 6,179 | 787 | 14.14 | **55.67** | `write` |
| 5 | `tool_calls` | `PASS` | 6,991 | 1,006 | 16.58 | **60.67** | `write` |
| 6 | `tool_calls` | `PASS` | 8,022 | 332 | 5.99 | **55.41** | `write` |
| 7 | `tool_calls` | `PASS` | 8,379 | 388 | 7.41 | **52.36** | `write` |
| 8 | `tool_calls` | `PASS` | 8,792 | 175 | 3.33 | **52.56** | `write` |
| 9 | `tool_calls` | `PASS` | 8,990 | 60 | 1.35 | **44.51** | `write` |
| 10 | `tool_calls` | `PASS` | 9,072 | 38 | 1.24 | **30.7** | `read` |
| 11 | `tool_calls` | `PASS` | 9,727 | 2,408 | 35.56 | **67.72** | `write` |
| 12 | `tool_calls` | `PASS` | 12,159 | 59 | 1.93 | **30.59** | `bash` |
| 13 | `tool_calls` | `PASS` | 12,244 | 27 | 0.93 | **29.09** | `bash` |
| 14 | `tool_calls` | `PASS` | 12,310 | 37 | 1.23 | **30.08** | `bash` |
| 15 | `tool_calls` | `PASS` | 12,388 | 32 | 1.09 | **29.45** | `bash` |
| 16 | `tool_calls` | `PASS` | 12,619 | 39 | 1.99 | **19.59** | `bash` |
| 17 | `tool_calls` | `PASS` | 13,437 | 40 | 3.64 | **10.99** | `bash` |
| 18 | `tool_calls` | `PASS` | 13,730 | 40 | 2.0 | **20.04** | `bash` |
| 19 | `tool_calls` | `PASS` | 13,867 | 42 | 1.53 | **27.48** | `bash` |
| 20 | `tool_calls` | `PASS` | 14,088 | 42 | 1.88 | **22.38** | `bash` |
| 21 | `tool_calls` | `PASS` | 14,180 | 344 | 6.66 | **51.63** | `write` |
| 22 | `tool_calls` | `PASS` | 14,547 | 786 | 11.3 | **69.57** | `write` |
| 23 | `tool_calls` | `PASS` | 15,358 | 1,004 | 14.05 | **71.44** | `write` |
| 24 | `tool_calls` | `PASS` | 16,387 | 336 | 5.15 | **65.19** | `write` |
| 25 | `tool_calls` | `PASS` | 16,748 | 371 | 5.89 | **62.94** | `write` |
| 26 | `tool_calls` | `PASS` | 17,144 | 175 | 2.77 | **63.07** | `write` |
| 27 | `tool_calls` | `PASS` | 17,342 | 32 | 0.83 | **38.49** | `bash` |
| 28 | `tool_calls` | `PASS` | 17,391 | 2,668 | 51.26 | **52.05** | `write` |

## Verification Output

```text
=== RUN   TestStore_ProjectCRUD
--- PASS: TestStore_ProjectCRUD (0.00s)
=== RUN   TestStore_IssueCRUD
--- PASS: TestStore_IssueCRUD (0.00s)
=== RUN   TestStore_IssueFiltering
--- PASS: TestStore_IssueFiltering (0.00s)
=== RUN   TestStore_Pagination
--- PASS: TestStore_Pagination (0.00s)
=== RUN   TestStore_Stats
--- PASS: TestStore_Stats (0.00s)
=== RUN   TestStore_Comments
--- PASS: TestStore_Comments (0.00s)
=== RUN   TestStore_Concurrency
--- PASS: TestStore_Concurrency (0.00s)
=== RUN   TestStore_PubSub
--- PASS: TestStore_PubSub (0.00s)
PASS
ok  	fluxo-trial	1.221s
```

# Report: `go_fluxo_compact_report`

## Summary

| Field | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-17T06:32:39.644545+00:00` |
| `framework` | `github.com/leviantech/fluxo v0.4.0` |
| `backend_url` | `http://127.0.0.1:8080` |
| `guardrail_mode` | `block` |
| `guardrail_blocks` | `0` |
| `passed_independent_verification` | `True` |
| `total_turns` | `12` |
| `total_prompt_tokens` | `63248` |
| `total_completion_tokens` | `5477` |
| `avg_eff_tok_s` | `46.19` |
| `wall_clock_s` | `125.67` |
| `tool_counts` | `{'write': 5, 'bash': 4, 'read': 1, 'edit': 1}` |

## Files Created

`README.md`, `app.go`, `app_test.go`, `go.mod`, `go.sum`, `main.go`, `store.go`

## Turn-by-Turn Telemetry

| Turn | Finish | Guardrail | Prompt Tok | Comp Tok | Elapsed (s) | Eff tok/s | Tools |
| ---: | :--- | :---: | ---: | ---: | ---: | ---: | :--- |
| 1 | `tool_calls` | `PASS` | 1,359 | 712 | 18.37 | **38.76** | `write` |
| 2 | `tool_calls` | `PASS` | 2,095 | 832 | 16.31 | **51.01** | `write` |
| 3 | `tool_calls` | `PASS` | 2,951 | 105 | 2.63 | **39.94** | `write` |
| 4 | `tool_calls` | `PASS` | 3,079 | 2,128 | 40.46 | **52.59** | `write` |
| 5 | `tool_calls` | `PASS` | 5,232 | 242 | 6.88 | **35.19** | `write` |
| 6 | `tool_calls` | `PASS` | 5,497 | 41 | 1.59 | **25.8** | `bash` |
| 7 | `tool_calls` | `PASS` | 5,564 | 25 | 0.86 | **28.97** | `bash` |
| 8 | `tool_calls` | `PASS` | 5,628 | 30 | 1.02 | **29.51** | `bash` |
| 9 | `tool_calls` | `PASS` | 5,825 | 25 | 1.66 | **15.03** | `read` |
| 10 | `tool_calls` | `PASS` | 7,954 | 909 | 17.39 | **52.28** | `edit` |
| 11 | `tool_calls` | `PASS` | 8,880 | 30 | 0.75 | **40.22** | `bash` |
| 12 | `stop` | `PASS` | 9,184 | 398 | 10.67 | **37.3** | `—` |

## Verification Output

```text
=== RUN   TestHealth
--- PASS: TestHealth (0.00s)
=== RUN   TestCreateTask_Valid
--- PASS: TestCreateTask_Valid (0.00s)
=== RUN   TestCreateTask_MissingTitle
--- PASS: TestCreateTask_MissingTitle (0.00s)
=== RUN   TestCreateTask_InvalidPriority
--- PASS: TestCreateTask_InvalidPriority (0.00s)
=== RUN   TestListTasks_All
--- PASS: TestListTasks_All (0.00s)
=== RUN   TestListTasks_FilterDone
--- PASS: TestListTasks_FilterDone (0.00s)
=== RUN   TestUpdateTask_Valid
--- PASS: TestUpdateTask_Valid (0.00s)
=== RUN   TestUpdateTask_NotFound
--- PASS: TestUpdateTask_NotFound (0.00s)
=== RUN   TestDeleteTask_Valid
--- PASS: TestDeleteTask_Valid (0.00s)
=== RUN   TestDeleteTask_NotFound
--- PASS: TestDeleteTask_NotFound (0.00s)
PASS
ok  	fluxo-trial	(cached)
```

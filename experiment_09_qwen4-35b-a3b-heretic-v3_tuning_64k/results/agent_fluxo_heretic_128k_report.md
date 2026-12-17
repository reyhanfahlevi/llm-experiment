# Report: `agent_fluxo_heretic_128k_report`

## Summary

| Field | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-17T08:15:14.602504+00:00` |
| `framework` | `github.com/leviantech/fluxo v0.4.0` |
| `backend_url` | `http://127.0.0.1:8080` |
| `guardrail_mode` | `block` |
| `guardrail_blocks` | `0` |
| `passed_independent_verification` | `False` |
| `total_turns` | `28` |
| `total_prompt_tokens` | `377741` |
| `total_completion_tokens` | `15941` |
| `avg_eff_tok_s` | `59.56` |
| `wall_clock_s` | `272.7` |
| `tool_counts` | `{'write': 14, 'bash': 9, 'edit': 5}` |

## Files Created

`README.md`, `api_test.go`, `app.go`, `go.mod`, `go.sum`, `handlers_comments.go`, `handlers_events.go`, `handlers_issues.go`, `handlers_projects.go`, `main.go`, `middleware.go`, `models.go`, `sse_test.go`, `store.go`, `store_test.go`

## Turn-by-Turn Telemetry

| Turn | Finish | Guardrail | Prompt Tok | Comp Tok | Elapsed (s) | Eff tok/s | Tools |
| ---: | :--- | :---: | ---: | ---: | ---: | ---: | :--- |
| 1 | `tool_calls` | `PASS` | 1,974 | 1,544 | 28.04 | **55.06** | `write` |
| 2 | `tool_calls` | `PASS` | 3,542 | 2,364 | 36.51 | **64.75** | `write` |
| 3 | `tool_calls` | `PASS` | 5,930 | 278 | 4.83 | **57.55** | `write` |
| 4 | `tool_calls` | `PASS` | 6,231 | 842 | 12.96 | **64.98** | `write` |
| 5 | `tool_calls` | `PASS` | 7,098 | 913 | 13.2 | **69.18** | `write` |
| 6 | `tool_calls` | `PASS` | 8,036 | 343 | 5.59 | **61.32** | `write` |
| 7 | `tool_calls` | `PASS` | 8,404 | 229 | 3.87 | **59.2** | `write` |
| 8 | `tool_calls` | `PASS` | 8,657 | 221 | 3.95 | **55.98** | `write` |
| 9 | `tool_calls` | `PASS` | 8,901 | 60 | 1.2 | **49.92** | `write` |
| 10 | `tool_calls` | `PASS` | 8,983 | 2,082 | 33.73 | **61.73** | `write` |
| 11 | `tool_calls` | `PASS` | 11,090 | 3,960 | 63.2 | **62.66** | `write` |
| 12 | `tool_calls` | `PASS` | 15,076 | 779 | 13.18 | **59.1** | `write` |
| 13 | `tool_calls` | `PASS` | 15,881 | 1,162 | 20.61 | **56.39** | `write` |
| 14 | `tool_calls` | `PASS` | 17,067 | 54 | 1.31 | **41.1** | `bash` |
| 15 | `tool_calls` | `PASS` | 17,147 | 27 | 0.82 | **32.86** | `bash` |
| 16 | `tool_calls` | `PASS` | 17,213 | 34 | 1.04 | **32.78** | `bash` |
| 17 | `tool_calls` | `PASS` | 17,313 | 195 | 4.76 | **40.98** | `edit` |
| 18 | `tool_calls` | `PASS` | 17,524 | 118 | 1.94 | **60.69** | `edit` |
| 19 | `tool_calls` | `PASS` | 17,658 | 48 | 1.0 | **48.22** | `bash` |
| 20 | `tool_calls` | `PASS` | 17,779 | 30 | 1.35 | **22.25** | `bash` |
| 21 | `tool_calls` | `PASS` | 17,882 | 29 | 1.16 | **24.99** | `bash` |
| 22 | `tool_calls` | `PASS` | 17,958 | 76 | 1.78 | **42.62** | `edit` |
| 23 | `tool_calls` | `PASS` | 18,050 | 78 | 1.35 | **57.66** | `edit` |
| 24 | `tool_calls` | `PASS` | 18,144 | 76 | 1.31 | **58.17** | `edit` |
| 25 | `tool_calls` | `PASS` | 18,236 | 34 | 0.65 | **52.1** | `bash` |
| 26 | `tool_calls` | `PASS` | 18,422 | 262 | 5.26 | **49.78** | `write` |
| 27 | `tool_calls` | `PASS` | 18,707 | 63 | 1.59 | **39.64** | `bash` |
| 28 | `tool_calls` | `PASS` | 18,838 | 40 | 1.45 | **27.62** | `bash` |

## Verification Output

```text
FAIL	fluxo-trial [build failed]
FAIL

# fluxo-trial [fluxo-trial.test]
.\middleware.go:8:29: undefined: gin
.\app.go:21:10: cannot use "/api/v1" (untyped string constant) as gin.HandlerFunc value in argument to app.Use
.\store_test.go:105:2: declared and not used: items
.\sse_test.go:8:2: "net/http/httptest" imported and not used
```

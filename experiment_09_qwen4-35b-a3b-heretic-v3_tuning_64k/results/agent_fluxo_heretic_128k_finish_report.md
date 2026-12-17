# Report: `agent_fluxo_heretic_128k_finish_report`

## Summary

| Field | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-17T08:21:37.970453+00:00` |
| `passed_verification` | `False` |
| `total_turns` | `34` |
| `total_prompt_tokens` | `591327` |
| `total_completion_tokens` | `7580` |
| `avg_eff_tok_s` | `49.43` |
| `wall_clock_s` | `174.79` |
| `tool_counts` | `{'bash': 22, 'read': 13, 'write': 7, 'edit': 2}` |

## Turn-by-Turn Telemetry

| Turn | Finish | Guardrail | Prompt Tok | Comp Tok | Elapsed (s) | Eff tok/s | Tools |
| ---: | :--- | :---: | ---: | ---: | ---: | ---: | :--- |
| 1 | `tool_calls` | `PASS` | 812 | 66 | 4.88 | **13.52** | `bash, bash` |
| 2 | `tool_calls` | `PASS` | 951 | 58 | 1.44 | **40.23** | `bash, bash` |
| 3 | `tool_calls` | `PASS` | 1,924 | 120 | 4.49 | **26.73** | `read, read, read, read, read` |
| 4 | `tool_calls` | `PASS` | 6,412 | 100 | 5.43 | **18.41** | `read, read, read, read` |
| 5 | `tool_calls` | `PASS` | 8,722 | 75 | 3.21 | **23.33** | `read, read, read` |
| 6 | `tool_calls` | `PASS` | 15,532 | 70 | 7.16 | **9.78** | `bash` |
| 7 | `tool_calls` | `PASS` | 15,646 | 64 | 1.52 | **42.14** | `bash` |
| 8 | `tool_calls` | `PASS` | 15,778 | 61 | 1.89 | **32.29** | `bash` |
| 9 | `tool_calls` | `PASS` | 16,092 | 61 | 3.0 | **20.3** | `bash` |
| 10 | `tool_calls` | `PASS` | 16,221 | 61 | 1.68 | **36.29** | `bash` |
| 11 | `tool_calls` | `PASS` | 16,379 | 61 | 1.79 | **34.03** | `bash` |
| 12 | `tool_calls` | `PASS` | 16,513 | 63 | 1.79 | **35.15** | `bash` |
| 13 | `tool_calls` | `PASS` | 16,736 | 62 | 2.57 | **24.08** | `bash` |
| 14 | `tool_calls` | `PASS` | 16,977 | 61 | 2.11 | **28.87** | `bash` |
| 15 | `tool_calls` | `PASS` | 17,079 | 62 | 1.35 | **45.93** | `bash` |
| 16 | `tool_calls` | `PASS` | 17,264 | 62 | 1.7 | **36.37** | `bash` |
| 17 | `tool_calls` | `PASS` | 17,383 | 62 | 1.49 | **41.65** | `bash` |
| 18 | `tool_calls` | `PASS` | 17,495 | 63 | 1.41 | **44.83** | `bash` |
| 19 | `tool_calls` | `PASS` | 17,646 | 352 | 6.96 | **50.59** | `write` |
| 20 | `tool_calls` | `PASS` | 18,021 | 213 | 3.25 | **65.6** | `write` |
| 21 | `tool_calls` | `PASS` | 18,257 | 887 | 14.06 | **63.07** | `write` |
| 22 | `tool_calls` | `PASS` | 19,169 | 936 | 12.69 | **73.78** | `write` |
| 23 | `tool_calls` | `PASS` | 20,130 | 353 | 4.92 | **71.74** | `write` |
| 24 | `tool_calls` | `PASS` | 20,508 | 241 | 3.92 | **61.46** | `write` |
| 25 | `tool_calls` | `PASS` | 20,773 | 1,731 | 23.83 | **72.63** | `write` |
| 26 | `tool_calls` | `PASS` | 22,528 | 70 | 1.59 | **44.01** | `bash` |
| 27 | `tool_calls` | `PASS` | 22,615 | 65 | 1.44 | **45.14** | `bash` |
| 28 | `tool_calls` | `PASS` | 22,761 | 25 | 1.13 | **22.16** | `read` |
| 29 | `tool_calls` | `PASS` | 24,844 | 588 | 11.36 | **51.74** | `edit` |
| 30 | `tool_calls` | `PASS` | 25,449 | 145 | 2.32 | **62.52** | `edit` |
| 31 | `tool_calls` | `PASS` | 25,612 | 55 | 1.01 | **54.49** | `bash` |
| 32 | `tool_calls` | `PASS` | 26,233 | 78 | 3.12 | **25.0** | `bash` |
| 33 | `tool_calls` | `PASS` | 26,328 | 67 | 1.4 | **47.87** | `bash` |
| 34 | `stop` | `PASS` | 26,537 | 542 | 11.41 | **47.52** | `—` |

## Verification Output

```text
=== RUN   TestHealth
--- PASS: TestHealth (0.00s)
=== RUN   TestDocs
--- PASS: TestDocs (0.00s)
=== RUN   TestAuth_MissingKey
--- PASS: TestAuth_MissingKey (0.00s)
=== RUN   TestAuth_InvalidKey
--- PASS: TestAuth_InvalidKey (0.00s)
=== RUN   TestProjects_CRUD
--- PASS: TestProjects_CRUD (0.00s)
=== RUN   TestProjects_Validation
--- PASS: TestProjects_Validation (0.00s)
=== RUN   TestProjects_DuplicateKey
--- PASS: TestProjects_DuplicateKey (0.00s)
=== RUN   TestProjects_Stats
--- PASS: TestProjects_Stats (0.00s)
=== RUN   TestIssues_CRUD
--- PASS: TestIssues_CRUD (0.00s)
=== RUN   TestIssues_Filtering
--- PASS: TestIssues_Filtering (0.00s)
=== RUN   TestIssues_Validation
--- PASS: TestIssues_Validation (0.00s)
=== RUN   TestComments_CRUD
--- PASS: TestComments_CRUD (0.00s)
=== RUN   TestComments_Validation
--- PASS: TestComments_Validation (0.00s)
=== RUN   TestSSE_Events
SSE test passed: received 2 events, first type=issue.created
--- PASS: TestSSE_Events (0.11s)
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
=== RUN   TestStore_Concurrency
--- PASS: TestStore_Concurrency (0.00s)
=== RUN   TestStore_Comments
--- PASS: TestStore_Comments (0.00s)
=== RUN   TestStore_Events
--- PASS: TestStore_Events (0.00s)
PASS
ok  	fluxo-trial	(cached)
```

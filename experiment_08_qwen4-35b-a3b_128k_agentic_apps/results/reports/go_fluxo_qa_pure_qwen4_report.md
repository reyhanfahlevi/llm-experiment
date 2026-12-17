# Report: `go_fluxo_qa_pure_qwen4_report`

## Summary

| Field | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-17T07:21:30.414402+00:00` |
| `passed_verification` | `False` |
| `pure_qwen4_autonomous` | `True` |
| `total_turns` | `16` |
| `total_prompt_tokens` | `150193` |
| `total_completion_tokens` | `602` |
| `wall_clock_s` | `90.53` |
| `tool_counts` | `{'bash': 8, 'read': 7, 'edit': 1}` |

## Turn-by-Turn Telemetry

| Turn | Finish | Guardrail | Prompt Tok | Comp Tok | Elapsed (s) | Eff tok/s | Tools |
| ---: | :--- | :---: | ---: | ---: | ---: | ---: | :--- |
| 1 | `tool_calls` | `PASS` | 545 | 34 | 1.99 | **17.11** | `bash` |
| 2 | `tool_calls` | `PASS` | 645 | 26 | 1.25 | **20.77** | `read` |
| 3 | `tool_calls` | `PASS` | 1,468 | 151 | 4.31 | **35.04** | `edit` |
| 4 | `tool_calls` | `PASS` | 1,637 | 34 | 0.69 | **48.96** | `bash` |
| 5 | `tool_calls` | `PASS` | 2,563 | 28 | 3.53 | **7.93** | `read` |
| 6 | `tool_calls` | `PASS` | 10,080 | 40 | 17.86 | **2.24** | `bash` |
| 7 | `tool_calls` | `PASS` | 10,199 | 35 | 1.54 | **22.71** | `bash` |
| 8 | `tool_calls` | `PASS` | 10,310 | 34 | 1.3 | **26.07** | `bash` |
| 9 | `tool_calls` | `PASS` | 12,305 | 27 | 3.14 | **8.6** | `bash` |
| 10 | `tool_calls` | `PASS` | 12,371 | 27 | 1.02 | **26.48** | `bash` |
| 11 | `tool_calls` | `PASS` | 12,914 | 24 | 1.98 | **12.13** | `read` |
| 12 | `tool_calls` | `PASS` | 13,172 | 25 | 1.62 | **15.45** | `read` |
| 13 | `tool_calls` | `PASS` | 13,984 | 24 | 2.11 | **11.4** | `read` |
| 14 | `tool_calls` | `PASS` | 15,052 | 24 | 2.47 | **9.7** | `read` |
| 15 | `tool_calls` | `PASS` | 15,276 | 24 | 1.52 | **15.82** | `read` |
| 16 | `tool_calls` | `PASS` | 17,672 | 45 | 7.33 | **6.14** | `bash` |

## Verification Output

```text
=== RUN   TestQA01_HealthEndpoint
--- PASS: TestQA01_HealthEndpoint (0.00s)
=== RUN   TestQA01_SwaggerDocs
--- PASS: TestQA01_SwaggerDocs (0.00s)
=== RUN   TestQA02_MissingAPIKey
    qa_e2e_test.go:110: expected 401 without API key, got 200
--- FAIL: TestQA02_MissingAPIKey (0.00s)
=== RUN   TestQA02_WrongAPIKey
    qa_e2e_test.go:119: expected 401 with wrong API key, got 200
--- FAIL: TestQA02_WrongAPIKey (0.00s)
=== RUN   TestQA02_MemberCannotDeleteProject
    qa_e2e_test.go:148: expected 200 for admin deleting project, got 403
--- FAIL: TestQA02_MemberCannotDeleteProject (0.00s)
=== RUN   TestQA02_MemberCannotCreateWebhook
    qa_e2e_test.go:185: expected 200 for admin creating webhook, got 403
--- FAIL: TestQA02_MemberCannotCreateWebhook (0.00s)
=== RUN   TestQA03_FullLifecycle
    qa_e2e_test.go:380: export CSV: 400 {"status":400,"message":"CSV format not supported in this endpoint"}
--- FAIL: TestQA03_FullLifecycle (0.00s)
=== RUN   TestQA04_MalformedJSON
--- PASS: TestQA04_MalformedJSON (0.00s)
=== RUN   TestQA04_EmptyTitle
--- PASS: TestQA04_EmptyTitle (0.00s)
=== RUN   TestQA04_InvalidPriority
--- PASS: TestQA04_InvalidPriority (0.00s)
=== RUN   TestQA04_DuplicateProjectKey
--- PASS: TestQA04_DuplicateProjectKey (0.00s)
=== RUN   TestQA04_NonExistentIDs
--- PASS: TestQA04_NonExistentIDs (0.00s)
=== RUN   TestQA04_MissingRequiredFields
--- PASS: TestQA04_MissingRequiredFields (0.00s)
=== RUN   TestQA05_SSEStreaming
--- PASS: TestQA05_SSEStreaming (30.30s)
=== RUN   TestQA06_ConcurrentLoad
--- PASS: TestQA06_ConcurrentLoad (0.01s)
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
=== RUN   TestStore_Milestones
--- PASS: TestStore_Milestones (0.00s)
=== RUN   TestStore_Webhooks
--- PASS: TestStore_Webhooks (0.00s)
FAIL
FAIL	fluxo-trial	30.532s
FAIL
```

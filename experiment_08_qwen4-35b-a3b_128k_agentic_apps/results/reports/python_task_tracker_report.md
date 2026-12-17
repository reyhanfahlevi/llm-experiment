# Report: `python_task_tracker_report`

## Summary

| Field | Value |
| :--- | :--- |
| `timestamp_utc` | `2026-12-17T06:09:51.302102+00:00` |
| `backend` | `cuda` |
| `guardrail_mode` | `block` |
| `guardrail_blocks` | `0` |
| `passed_independent_verification` | `True` |
| `total_turns` | `14` |
| `total_prompt_tokens` | `83846` |
| `total_completion_tokens` | `7500` |
| `avg_eff_tok_s` | `43.53` |
| `wall_clock_s` | `173.58` |
| `tool_counts` | `{'write': 4, 'bash': 10}` |

## Files Created

`README.md`, `__pycache__\app.cpython-312.pyc`, `__pycache__\test_app.cpython-312.pyc`, `app.py`, `test_app.py`

## Turn-by-Turn Telemetry

| Turn | Finish | Guardrail | Prompt Tok | Comp Tok | Elapsed (s) | Eff tok/s | Tools |
| ---: | :--- | :---: | ---: | ---: | ---: | ---: | :--- |
| 1 | `tool_calls` | `PASS` | 891 | 2,220 | 77.04 | **28.82** | `write` |
| 2 | `tool_calls` | `PASS` | 3,135 | 1,993 | 33.6 | **59.32** | `write` |
| 3 | `tool_calls` | `PASS` | 5,153 | 699 | 14.3 | **48.88** | `write` |
| 4 | `tool_calls` | `PASS` | 5,876 | 68 | 1.68 | **40.59** | `bash` |
| 5 | `tool_calls` | `PASS` | 5,970 | 32 | 1.02 | **31.29** | `bash` |
| 6 | `tool_calls` | `PASS` | 6,041 | 44 | 1.29 | **34.1** | `bash` |
| 7 | `tool_calls` | `PASS` | 6,141 | 28 | 1.19 | **23.53** | `bash` |
| 8 | `tool_calls` | `PASS` | 6,195 | 31 | 0.83 | **37.24** | `bash` |
| 9 | `tool_calls` | `PASS` | 6,252 | 46 | 0.98 | **46.72** | `bash` |
| 10 | `tool_calls` | `PASS` | 7,272 | 49 | 3.5 | **13.99** | `bash` |
| 11 | `tool_calls` | `PASS` | 7,347 | 48 | 1.2 | **40.08** | `bash` |
| 12 | `tool_calls` | `PASS` | 7,428 | 31 | 0.89 | **34.96** | `bash` |
| 13 | `tool_calls` | `PASS` | 7,613 | 67 | 2.0 | **33.54** | `bash` |
| 14 | `tool_calls` | `PASS` | 8,532 | 2,144 | 32.78 | **65.4** | `write` |

## Verification Output

```text
test_create_task (test_app.TaskAPITestCase.test_create_task) ... ok
test_create_task_default_priority (test_app.TaskAPITestCase.test_create_task_default_priority) ... ok
test_create_task_empty_title (test_app.TaskAPITestCase.test_create_task_empty_title) ... ok
test_create_task_invalid_json (test_app.TaskAPITestCase.test_create_task_invalid_json) ... ok
test_create_task_invalid_priority (test_app.TaskAPITestCase.test_create_task_invalid_priority) ... ok
test_create_task_missing_title (test_app.TaskAPITestCase.test_create_task_missing_title) ... ok
test_delete_task (test_app.TaskAPITestCase.test_delete_task) ... ok
test_delete_task_not_found (test_app.TaskAPITestCase.test_delete_task_not_found) ... ok
test_filter_done_false (test_app.TaskAPITestCase.test_filter_done_false) ... ok
test_filter_done_true (test_app.TaskAPITestCase.test_filter_done_true) ... ok
test_health (test_app.TaskAPITestCase.test_health) ... ok
test_list_tasks (test_app.TaskAPITestCase.test_list_tasks) ... ok
test_patch_task_done (test_app.TaskAPITestCase.test_patch_task_done) ... ok
test_patch_task_not_found (test_app.TaskAPITestCase.test_patch_task_not_found) ... ok
test_patch_task_priority (test_app.TaskAPITestCase.test_patch_task_priority) ... ok
test_patch_task_title (test_app.TaskAPITestCase.test_patch_task_title) ... ok
test_unknown_route (test_app.TaskAPITestCase.test_unknown_route) ... ok

----------------------------------------------------------------------
Ran 17 tests in 0.120s

OK
```

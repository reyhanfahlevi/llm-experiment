"""
Phase 3 Autonomous QA & Bug-Fix Iteration Agent (Go + github.com/leviantech/fluxo v0.4.0).

Runs against the live RustingStrata 128K dashboard (http://127.0.0.1:8080) via llm-router
(guardrail=block). Reads the current Go codebase, builds & runs live black-box QA tests
against the real HTTP server (auth, RBAC, CRUD, milestones, webhooks/HMAC, metrics,
JSON/CSV export, SSE stream, negative/fuzz edge cases, concurrent stress), fixes any
bugs discovered, re-verifies `go test -v ./...`, and writes `QA_REPORT.md`.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from run_agent_fluxo_bench import PROFILES_DIR, ROUTER_EXE, TOOLS, exec_tool, post_chat, wait_http


def build_qa_context(workdir: Path) -> str:
    parts = ["=== CURRENT GO + FLUXO CODEBASE FOR QA TESTING ==="]
    for f in sorted(workdir.glob("*.go")):
        parts.append(f"\n--- FILE: {f.name} ---\n```go\n{f.read_text(encoding='utf-8', errors='replace')}\n```")
    return "\n\n".join(parts)


QA_PROMPT = """You are an autonomous **Senior QA & Reliability Engineer** testing the Go + `github.com/leviantech/fluxo v0.4.0` service in this workspace.

### Mission (Iterate until 100% QA PASS):
1. Write a thorough **Black-Box E2E QA Test Suite** in `qa_e2e_test.go` (package `main`) that starts a REAL `httptest.NewServer(NewApp())` (using real TCP loopback HTTP client `srv.Client()` so it tests full HTTP serialization, headers, status codes, streaming, and concurrency end-to-end!):
   - **QA-01 Health & OpenAPI/Swagger**: `GET /health` (200) and `GET /docs` (200).
   - **QA-02 Security & RBAC**: Missing `X-API-Key` -> 401; wrong `X-API-Key` -> 401; member (`dev-user-key`) trying admin-only `DELETE /api/v1/projects/:id` or webhook admin routes -> 403; admin (`dev-admin-key`) succeeds.
   - **QA-03 Full Lifecycle E2E**: Create project -> create milestone -> create 3 issues (linked to milestone, different priorities/statuses) -> list with `?status=`, `?priority=`, `?q=`, `?limit=&offset=` -> update issue status to `done` -> verify milestone progress % & project stats -> add & list comments -> export JSON & CSV (verify CSV header & rows) -> verify `/api/v1/metrics` counters > 0 -> delete issue & project.
   - **QA-04 Negative & Edge Cases**: Malformed JSON body (400), empty title (400), invalid priority enum (400), duplicate project key (400/409), non-existent IDs on GET/PATCH/DELETE (404), non-numeric ID in path (400).
   - **QA-05 Live SSE Streaming**: Connect to `GET /api/v1/events?max_events=2` over real HTTP, trigger 2 mutations in a goroutine, verify 2 `data:` SSE frames arrive cleanly without hanging.
   - **QA-06 Concurrent Load QA**: Launch 15 concurrent goroutines creating, reading, updating, and listing issues simultaneously; assert zero 500 errors and consistent final counts.
2. Run `go test -v ./...` via `bash`.
3. **Iterate & Fix**: If ANY QA test fails or exposes a real bug in `app.go` / `store.go` / `handlers_*.go` / `middleware.go` / `metrics.go` / `export.go`, fix the Go code using `edit`/`write` and re-run `go test -v ./...` until **EVERY SINGLE TEST PASSES** (0 failures).
4. Run `go build -o fluxo-tracker.exe .` to verify clean production binary compilation.
5. Write `QA_REPORT.md` summarizing every QA case (`QA-01`..`QA-06`), any bugs found & fixed during iteration, and the final `go test` results.
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Run autonomous QA iteration agent on Go+Fluxo app.")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8080")
    parser.add_argument("--max-turns", type=int, default=24)
    parser.add_argument("--workdir", default=r"D:\Project\llm-experiments\benchmarks\agent_fluxo_trial")
    parser.add_argument("--out", default=r"D:\Project\llm-experiments\benchmarks\agent_fluxo_qa_report.json")
    args = parser.parse_args()

    workdir = Path(args.workdir)
    code_ctx = build_qa_context(workdir)

    router_port = 18007
    router_log = Path(args.out).with_name("agent_fluxo_qa_router.log")
    active_profile = Path(os.environ.get("LOCALAPPDATA", "")) / "rusting_strata" / "profile-qwen4exp-40x256-912.f32"

    router_env = os.environ.copy()
    router_env.update(
        {
            "ROUTER_ADDR": f"127.0.0.1:{router_port}",
            "FAST_BACKEND_URL": args.backend_url.rstrip("/"),
            "HEAVY_BACKEND_URL": args.backend_url.rstrip("/"),
            "EXPERT_PROFILES_DIR": str(PROFILES_DIR),
            "ACTIVE_EXPERT_PROFILE": str(active_profile),
            "HEAVY_MODEL_FILE": "Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf",
            "INITIAL_EXPERT_PROFILE": "coding-backend",
            "AUTO_SWITCH_PROFILE": "false",
            "GUARDRAIL_MODE": "block",
        }
    )

    with router_log.open("w", encoding="utf-8") as f_rt:
        rt_proc = subprocess.Popen([str(ROUTER_EXE)], stdout=f_rt, stderr=subprocess.STDOUT, env=router_env)
        try:
            print("[1/3] Waiting for llm-router -> live RustingStrata 128K dashboard...", flush=True)
            wait_http(router_port, "/health", rt_proc, timeout_s=45)
            print("[2/3] Running Autonomous QA & Bug-Fix Iteration Loop...", flush=True)

            messages: list[dict] = [
                {
                    "role": "system",
                    "content": (
                        "You are an autonomous QA & Go Reliability Engineer. Write `qa_e2e_test.go`, run `go test -v ./...`, "
                        "fix any bugs you discover in the Go codebase, rebuild, and write `QA_REPORT.md`."
                    ),
                },
                {"role": "user", "content": f"{code_ctx}\n\n{QA_PROMPT}"},
            ]

            turns = []
            tool_counts: dict[str, int] = {}
            total_prompt_tok = 0
            total_comp_tok = 0
            max_prompt_tok = 0
            total_llm_s = 0.0
            guardrail_blocks = 0
            t_start = time.perf_counter()

            for turn_idx in range(1, args.max_turns + 1):
                resp, hdrs, elapsed = post_chat(
                    router_port,
                    {
                        "model": "heavy-35b",
                        "messages": messages,
                        "tools": TOOLS,
                        "tool_choice": "auto",
                        "max_tokens": 12288,
                        "temperature": 0.2,
                        "chat_template_kwargs": {"enable_thinking": False},
                    },
                )
                usage = resp.get("usage") or {}
                ptok = int(usage.get("prompt_tokens") or 0)
                ctok = int(usage.get("completion_tokens") or 0)
                total_prompt_tok += ptok
                total_comp_tok += ctok
                max_prompt_tok = max(max_prompt_tok, ptok)
                total_llm_s += elapsed

                g_status = hdrs.get("x-guardrail-status", "NONE")
                if g_status == "BLOCKED":
                    guardrail_blocks += 1

                choice = resp["choices"][0]
                msg = choice["message"]
                finish_reason = choice.get("finish_reason")
                tool_calls = msg.get("tool_calls") or []
                tps = round(ctok / elapsed, 2) if elapsed > 0 and ctok > 0 else 0.0

                print(
                    f"  qa-turn {turn_idx:02d}: finish={finish_reason} | tools={len(tool_calls)} "
                    f"| guardrail={g_status} | p={ptok} c={ctok} | {elapsed:.2f}s ({tps} tok/s)",
                    flush=True,
                )
                turns.append(
                    {
                        "turn": turn_idx,
                        "finish_reason": finish_reason,
                        "guardrail_status": g_status,
                        "prompt_tokens": ptok,
                        "completion_tokens": ctok,
                        "elapsed_s": round(elapsed, 2),
                        "eff_tok_s": tps,
                        "tool_calls": [tc["function"]["name"] for tc in tool_calls],
                    }
                )

                messages.append(msg)
                if not tool_calls:
                    break

                for tc in tool_calls:
                    fn_name = tc["function"]["name"]
                    tool_counts[fn_name] = tool_counts.get(fn_name, 0) + 1
                    try:
                        fn_args = json.loads(tc["function"].get("arguments") or "{}")
                    except json.JSONDecodeError as e:
                        tool_out = f"ERROR: invalid JSON arguments: {e}"
                    else:
                        tool_out = exec_tool(workdir, fn_name, fn_args)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.get("id", f"call_qa_{turn_idx}"),
                            "name": fn_name,
                            "content": tool_out,
                        }
                    )

            wall_s = round(time.perf_counter() - t_start, 2)
            print("[3/3] Independent QA verification (`go test -v ./...`)...", flush=True)
            verify = subprocess.run(
                ["go", "test", "-v", "./..."],
                cwd=str(workdir),
                capture_output=True,
                text=True,
                timeout=90,
            )
            passed = verify.returncode == 0 and (workdir / "qa_e2e_test.go").exists()
            print(
                f"  QA Verified={passed} | max_ctx={max_prompt_tok} | wall={wall_s}s | turns={len(turns)} | tools={tool_counts}",
                flush=True,
            )

            report = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "phase": "QA E2E & Bug-Fix Iteration",
                "backend_url": args.backend_url,
                "guardrail_mode": "block",
                "guardrail_blocks": guardrail_blocks,
                "passed_qa_verification": passed,
                "max_prompt_tokens": max_prompt_tok,
                "total_turns": len(turns),
                "tool_counts": tool_counts,
                "total_prompt_tokens": total_prompt_tok,
                "total_completion_tokens": total_comp_tok,
                "total_llm_s": round(total_llm_s, 2),
                "avg_eff_tok_s": round(total_comp_tok / total_llm_s, 2) if total_llm_s > 0 else 0.0,
                "wall_clock_s": wall_s,
                "turns": turns,
                "verify_returncode": verify.returncode,
                "verify_output": (verify.stdout + "\n" + verify.stderr).strip(),
            }
            out_path = Path(args.out)
            out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"Saved QA report to {out_path}", flush=True)
            return 0 if passed else 1
        finally:
            rt_proc.terminate()
            try:
                rt_proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                rt_proc.kill()


if __name__ == "__main__":
    sys.exit(main())

"""
Deep 128K-Context Agentic Engineering Stress Benchmark (Go + github.com/leviantech/fluxo v0.4.0).

Loads the existing Go + Fluxo codebase plus an extensive engineering specification & audit
handbook (~45K tokens) into context, then drives a 36-turn autonomous coding loop via
llm-router (guardrail=block) -> live RustingStrata 128K dashboard (http://127.0.0.1:8080)
to add Milestones, Webhooks (HMAC-SHA256), Metrics, Export (JSON/CSV), full integration/SSE/
benchmark test suites, and verify `go test -v ./...` + `go test -bench=. ./...`.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from run_agent_fluxo_bench import PROFILES_DIR, ROUTER_EXE, TOOLS, exec_tool, post_chat, wait_http


def build_engineering_handbook(workdir: Path, target_blocks: int = 320) -> str:
    """Build a realistic ~40K-token Go/SRE engineering spec & codebase snapshot."""
    parts: list[str] = [
        "=== EXISTING CODEBASE SNAPSHOT (D:\\Project\\llm-experiments\\benchmarks\\agent_fluxo_trial) ==="
    ]
    for f in sorted(workdir.glob("*.go")):
        content = f.read_text(encoding="utf-8", errors="replace")
        parts.append(f"\n--- FILE: {f.name} ---\n```go\n{content}\n```")

    parts.append("\n=== ENTERPRISE ENGINEERING HANDBOOK, SLA STANDARDS & MIGRATION RUNBOOK ===")
    domains = [
        ("auth-rbac", "API Key & RBAC Enforcement", "fluxo.Middleware + ctx.SetAuthenticatedUser"),
        ("milestones", "Milestone Tracking & Progress Rollup", "GET/POST/PATCH/DELETE /api/v1/projects/:project_id/milestones"),
        ("webhooks", "HMAC-SHA256 Webhook Delivery & Retry", "X-Fluxo-Signature header + exponential backoff"),
        ("metrics", "Low-Overhead Request Telemetry", "atomic.Int64 counters + p95/avg latency tracking"),
        ("export", "Deterministic JSON & CSV Project Export", "Content-Type negotiation via ?format=json|csv"),
        ("sse-broker", "Server-Sent Events Fan-Out & Backpressure", "non-blocking channel send + stream.Done() cleanup"),
        ("testing", "Hermetic httptest & Benchmark Standards", "zero external sockets, deterministic assertions, Go benchmarks"),
    ]
    for i in range(target_blocks):
        dom, title, detail = domains[i % len(domains)]
        rev = f"RFC-2026-{i + 1:04d}"
        parts.append(
            f"[{rev} | Domain: {dom} | {title}] "
            f"Standard requirement for production Go services built on github.com/leviantech/fluxo v0.4.0: "
            f"All handlers MUST use strongly-typed request/response DTOs with `json`, `uri`, `form`, `header`, and `validate` tags. "
            f"Implementation guideline ({detail}): maintain strict mutex lock ordering, avoid holding write locks during I/O or channel fan-out, "
            f"return typed fluxo.HTTPError values (BadRequest 400, Unauthorized 401, Forbidden 403, NotFound 404), and guarantee deterministic JSON output. "
            f"Verification gate #{i + 1:03d}: unit tests via `httptest.NewRecorder()` and `app.ServeHTTP(rec, req)` must complete under 50ms per suite without flakiness."
        )
    return "\n\n".join(parts)


DEEP_TASK = """You are extending the existing Go + `github.com/leviantech/fluxo v0.4.0` Project & Issue Tracker in this workspace (already shown in the codebase snapshot above).

### Rules:
- Do NOT overwrite `go.mod` or `go.sum`, and do NOT run `go get`.
- Use ONLY Go standard library + `github.com/leviantech/fluxo` (and `github.com/gin-gonic/gin` already in `go.mod`).
- Start calling `write` / `edit` immediately on Turn 1 (do NOT waste turns on `ls` or `go doc`).

### New Features & Test Suites to Implement:
1. **Milestones (`handlers_milestones.go` + updates to `models.go`, `store.go`, `app.go`)**:
   - `Milestone` (`ID`, `ProjectID`, `Title`, `DueDate`, `Status` in `open|closed`, `CreatedAt`)
   - Add optional `MilestoneID *int` to `Issue`
   - `POST /api/v1/projects/:project_id/milestones`, `GET /api/v1/projects/:project_id/milestones`, `PATCH /api/v1/milestones/:id`, `DELETE /api/v1/milestones/:id`
   - `GET /api/v1/milestones/:id/progress` -> returns total issues, done issues, and `completion_pct` (float64)
2. **Webhooks (`handlers_webhooks.go` + store support)**:
   - `Webhook` (`ID`, `ProjectID`, `URL`, `Secret`, `Events []string`, `Active bool`, `CreatedAt`)
   - `POST /api/v1/projects/:project_id/webhooks` (admin only -> `fluxo.Forbidden` for non-admin), `GET /api/v1/projects/:project_id/webhooks`, `DELETE /api/v1/webhooks/:id` (admin only)
   - Helper `SignWebhookPayload(secret string, payload []byte) string` using `crypto/hmac` + `crypto/sha256` (hex `sha256=...`)
3. **Metrics (`metrics.go`)**:
   - Thread-safe `MetricsCollector` (`sync/atomic` + per-route counters) middleware wired via `app.Use(...)`
   - `GET /api/v1/metrics` -> returns `total_requests`, `total_errors`, `avg_latency_ms`, and `by_method` map
4. **Export (`export.go`)**:
   - `GET /api/v1/projects/:id/export` supporting `?format=json` (default, returns project + issues + milestones + comments) and `?format=csv` (writes CSV of project issues with `Content-Type: text/csv`)
5. **Comprehensive Test & Benchmark Suites**:
   - `api_test.go`: full `httptest` integration tests covering `/health`, auth 401 & RBAC 403, projects CRUD + stats, issues CRUD + filtering/pagination, comments, milestones + progress %, webhooks CRUD + HMAC signature check, metrics endpoint, export JSON & CSV, and `/docs` Swagger.
   - `sse_test.go`: bounded SSE test (`GET /api/v1/events?max_events=2`) verifying real-time event streaming.
   - `bench_test.go`: Go benchmarks (`BenchmarkStoreCreateIssue`, `BenchmarkAPIHealth`, `BenchmarkAPICreateAndListIssues`).
6. **`README.md`**: complete updated API reference and benchmark commands.
7. Run `go test -v ./...`, `go test -bench=. -benchtime=200ms ./...`, and `go build -o fluxo-tracker.exe .` via `bash` and confirm EVERY test and build passes before finishing!
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Run deep 128K Go+Fluxo agentic benchmark.")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8080")
    parser.add_argument("--max-turns", type=int, default=36)
    parser.add_argument("--handbook-blocks", type=int, default=320)
    parser.add_argument("--workdir", default=r"D:\Project\llm-experiments\benchmarks\agent_fluxo_trial")
    parser.add_argument("--out", default=r"D:\Project\llm-experiments\benchmarks\agent_fluxo_deep128k_report.json")
    args = parser.parse_args()

    workdir = Path(args.workdir)
    assert (workdir / "go.mod").exists(), f"go.mod missing in {workdir}"

    handbook = build_engineering_handbook(workdir, target_blocks=args.handbook_blocks)
    print(f"[0/3] Built engineering handbook + codebase snapshot: {len(handbook):,} chars", flush=True)

    router_port = 18006
    router_log = Path(args.out).with_name("agent_fluxo_deep128k_router.log")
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
            print("[2/3] Running Deep 128K Go + Fluxo agentic loop...", flush=True)

            messages: list[dict] = [
                {
                    "role": "system",
                    "content": (
                        "You are a senior autonomous Go backend architect. Use the provided tools (`write`, `read`, `edit`, `bash`) "
                        "to extend the `github.com/leviantech/fluxo` service and verify all tests, benchmarks, and build pass."
                    ),
                },
                {"role": "user", "content": f"{handbook}\n\n{DEEP_TASK}"},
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
                        "max_tokens": 4096,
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
                    f"  turn {turn_idx:02d}: finish={finish_reason} | tools={len(tool_calls)} "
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
                            "tool_call_id": tc.get("id", f"call_{turn_idx}"),
                            "name": fn_name,
                            "content": tool_out,
                        }
                    )

            wall_s = round(time.perf_counter() - t_start, 2)
            print("[3/3] Independent verification (`go test -v ./...`)...", flush=True)
            verify = subprocess.run(
                ["go", "test", "-v", "./..."],
                cwd=str(workdir),
                capture_output=True,
                text=True,
                timeout=90,
            )
            files_created = sorted(str(p.relative_to(workdir)) for p in workdir.rglob("*") if p.is_file())
            passed = verify.returncode == 0
            print(
                f"  Verified={passed} | max_ctx={max_prompt_tok} | files={len(files_created)} | wall={wall_s}s | turns={len(turns)} | tools={tool_counts}",
                flush=True,
            )

            report = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "framework": "github.com/leviantech/fluxo v0.4.0 (Deep 128K Stress)",
                "backend_url": args.backend_url,
                "guardrail_mode": "block",
                "guardrail_blocks": guardrail_blocks,
                "passed_independent_verification": passed,
                "max_prompt_tokens": max_prompt_tok,
                "files_created": files_created,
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
            print(f"Saved Deep 128K Go+Fluxo report to {out_path}", flush=True)
            return 0 if passed else 1
        finally:
            rt_proc.terminate()
            try:
                rt_proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                rt_proc.kill()


if __name__ == "__main__":
    sys.exit(main())

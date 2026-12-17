"""
Pi-style Agentic Go App Creation Benchmark using github.com/leviantech/fluxo v0.4.0.
Runs through llm-router (guardrail=block) -> live RustingStrata dashboard (http://127.0.0.1:8080).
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

ROUTER_EXE = Path(r"D:\Project\llm-experiments\router\target\release\llm-router.exe")
PROFILES_DIR = Path(r"D:\Project\llm-experiments\profiles\qwen4-35b-a3b")

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "write",
            "description": "Write or overwrite a file in the Go project workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path inside workspace"},
                    "content": {"type": "string", "description": "Full file content"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read",
            "description": "Read a file from the Go project workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit",
            "description": "Replace an exact string in an existing file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_text": {"type": "string"},
                    "new_text": {"type": "string"},
                },
                "required": ["path", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "bash",
            "description": "Run a shell command inside the Go project workspace (e.g. `go test -v ./...`).",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                },
                "required": ["command"],
            },
        },
    },
]

TASK_PROMPT = """Build a comprehensive, production-style, type-safe Go REST API **Project & Issue Tracker** application in the current workspace using **`github.com/leviantech/fluxo`** (already installed in `go.mod` — do NOT run `go get` or overwrite `go.mod`/`go.sum`).

### `github.com/leviantech/fluxo` v0.4.0 API Reference:
- `app := fluxo.New().WithSwagger("Fluxo Issue Tracker API", "1.0.0")` (serves OpenAPI/Swagger UI at `/docs`, implements `http.Handler` via `app.ServeHTTP(w, r)` and `app.Start(":8090")`).
- Route registration: `app.GET`, `app.POST`, `app.PATCH`, `app.DELETE`, `app.Use(...)`, `app.Group(path, middleware...)`.
- Type-safe handler:
  `fluxo.Handle[Req, Res](func(ctx *fluxo.Context, req Req) (Res, error) { ... })`
  - Automatically binds JSON body (`json:"..."`), query params (`form:"..."`), path params (`uri:"id"`), headers (`header:"X-API-Key"`), and validates struct tags (`validate:"required,omitempty,oneof=..."`).
  - Returns HTTP 400 on binding/validation error automatically.
  - Typed HTTP errors: `fluxo.BadRequest(msg)`, `fluxo.Unauthorized(msg)`, `fluxo.Forbidden(msg)`, `fluxo.NotFound(msg)`, `fluxo.InternalServerError(msg)`.
- Type-safe middleware:
  `fluxo.Middleware[Req](func(ctx *fluxo.Context, req Req) error { ... })`
  - Inside middleware, store user via `ctx.SetAuthenticatedUser(user)`; read in handlers via `ctx.GetAuthenticatedUser(&user)` or `fluxo.AuthenticatedUser[User](ctx.Request.Context())`.
- Type-safe SSE handler:
  `fluxo.HandleSSE[Req](func(ctx *fluxo.Context, req Req, stream *fluxo.SSEStream) error { ... })`
  - Use `stream.Send(eventName, payload)` and `select { case <-stream.Done(): ... }`.

### Important:
- Do NOT run `go doc`, `ls`, `dir`, or explore module caches — start calling `write` on Turn 1 to create every file cleanly using the API reference above, then run `go test -v ./...`!

### Architecture & Files to Create (package `main`):
1. `models.go`:
   - `User` (`ID`, `Name`, `Role`), `Project` (`ID`, `Key`, `Name`, `Description`, `CreatedAt`), `Issue` (`ID`, `ProjectID`, `Title`, `Description`, `Status` in `open|in_progress|review|done`, `Priority` in `low|medium|high|critical`, `Assignee`, `Labels []string`, `CreatedBy`, `CreatedAt`, `UpdatedAt`), `Comment` (`ID`, `IssueID`, `Author`, `Body`, `CreatedAt`), `ProjectStats`, `AuditEvent`.
   - All request/response DTO structs with `json`, `uri`, `form`, `header`, and `validate` tags.
2. `store.go`:
   - Thread-safe in-memory `Store` (`sync.RWMutex`) storing projects, issues, comments, and an event pub/sub broker (`Subscribe() (chan AuditEvent, func())` + `Publish(AuditEvent)`).
   - Full CRUD + query filtering (`status`, `priority`, `assignee`, `q` substring search on title/description) + pagination (`limit`, `offset`, returning `items` & `total`) + `ProjectStats` aggregation (counts by status & priority).
3. `middleware.go`:
   - `APIKeyAuthMiddleware()` using `fluxo.Middleware` reading header `X-API-Key`: accepts `"dev-admin-key"` (`role: "admin"`, `name: "Admin"`) and `"dev-user-key"` (`role: "member"`, `name: "Member"`), rejects missing/invalid keys with `fluxo.Unauthorized("invalid or missing X-API-Key")`.
4. `handlers_projects.go`:
   - `POST /api/v1/projects` (admin or member, validates unique uppercase project `key` 2–10 chars), `GET /api/v1/projects`, `GET /api/v1/projects/:id`, `DELETE /api/v1/projects/:id` (admin only -> `fluxo.Forbidden` for non-admin), `GET /api/v1/projects/:id/stats`.
5. `handlers_issues.go`:
   - `POST /api/v1/projects/:project_id/issues` (records `CreatedBy` from authenticated user, publishes `issue.created` event), `GET /api/v1/projects/:project_id/issues` (supports `status`, `priority`, `assignee`, `q`, `limit`, `offset`), `GET /api/v1/issues/:id`, `PATCH /api/v1/issues/:id` (publishes `issue.updated`), `DELETE /api/v1/issues/:id` (publishes `issue.deleted`).
6. `handlers_comments.go`:
   - `POST /api/v1/issues/:id/comments` (author from authenticated user, publishes `comment.created`), `GET /api/v1/issues/:id/comments`.
7. `handlers_events.go`:
   - `GET /api/v1/events` using `fluxo.HandleSSE` that streams live `AuditEvent`s from the store broker and exits cleanly when `stream.Done()` closes (also supports optional `?max_events=N` query param so tests can cleanly verify bounded SSE streams!).
8. `app.go` & `main.go`:
   - `NewApp() *fluxo.App` wiring `GET /health` (public), Swagger `/docs`, and `/api/v1` group protected by `APIKeyAuthMiddleware()`.
   - `main.go` starts `NewApp().Start(":8090")`.
9. Comprehensive Tests:
   - `store_test.go`: unit tests for CRUD, filtering, pagination, stats aggregation, and concurrent goroutine safety (`sync.WaitGroup`).
   - `api_test.go`: full `httptest` integration tests covering `/health`, auth 401 & RBAC 403 (`DELETE /api/v1/projects/:id`), validation 400, 404, projects CRUD + stats, issues CRUD + filtering/search/pagination, comments CRUD, and `/docs` Swagger availability.
   - `sse_test.go`: `httptest` test verifying `GET /api/v1/events?max_events=2` receives real-time SSE frames when issues are created in a concurrent goroutine.
10. `README.md`: complete API table, auth keys, and curl examples.
11. Run `go test -v ./...` using `bash` and confirm ALL tests pass before giving your final summary.
"""


def wait_http(port: int, path: str, proc: subprocess.Popen, timeout_s: int = 45) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Process on :{port} exited early with code {proc.returncode}")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("GET", path)
            resp = conn.getresponse()
            resp.read()
            if resp.status == 200:
                return
        except Exception:
            time.sleep(0.5)
        finally:
            conn.close()
    raise TimeoutError(f"Timed out waiting for 127.0.0.1:{port}{path}")


def post_chat(port: int, payload: dict) -> tuple[dict, dict, float]:
    data = json.dumps(payload).encode("utf-8")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=300)
    t0 = time.perf_counter()
    try:
        conn.request(
            "POST",
            "/v1/chat/completions",
            body=data,
            headers={"Content-Type": "application/json"},
        )
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        elapsed = time.perf_counter() - t0
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status}: {raw}")
        return json.loads(raw), hdrs, elapsed
    finally:
        conn.close()


def safe_resolve(workdir: Path, rel: str) -> Path:
    target = (workdir / rel).resolve()
    if workdir.resolve() not in target.parents and target != workdir.resolve():
        raise ValueError(f"Path escapes workspace: {rel}")
    return target


def exec_tool(workdir: Path, name: str, args: dict) -> str:
    try:
        if name == "write":
            if Path(args["path"]).name in {"go.mod", "go.sum"}:
                return "ERROR: do not overwrite go.mod or go.sum"
            p = safe_resolve(workdir, args["path"])
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(args["content"], encoding="utf-8")
            return f"Wrote {len(args['content'])} bytes to {args['path']}"
        if name == "read":
            p = safe_resolve(workdir, args["path"])
            return p.read_text(encoding="utf-8")
        if name == "edit":
            p = safe_resolve(workdir, args["path"])
            txt = p.read_text(encoding="utf-8")
            if args["old_text"] not in txt:
                return "ERROR: old_text not found in file"
            p.write_text(txt.replace(args["old_text"], args["new_text"], 1), encoding="utf-8")
            return f"Edited {args['path']}"
        if name == "bash":
            res = subprocess.run(
                args["command"],
                shell=True,
                cwd=str(workdir),
                capture_output=True,
                text=True,
                timeout=90,
            )
            out = (res.stdout or "") + (res.stderr or "")
            return f"exit_code={res.returncode}\n{out[-3500:]}"
        return f"ERROR: unknown tool {name}"
    except Exception as exc:
        return f"ERROR: {exc}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Pi-style Go+Fluxo agentic app benchmark.")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8080")
    parser.add_argument("--max-turns", type=int, default=28)
    parser.add_argument("--workdir", default=r"D:\Project\llm-experiments\benchmarks\agent_fluxo_trial")
    parser.add_argument("--out", default=r"D:\Project\llm-experiments\benchmarks\agent_fluxo_trial_report.json")
    args = parser.parse_args()

    workdir = Path(args.workdir)
    assert (workdir / "go.mod").exists(), f"go.mod missing in {workdir}"
    # Clean any old generated source files while preserving go.mod/go.sum
    for f in list(workdir.iterdir()):
        if f.name not in {"go.mod", "go.sum"} and f.is_file():
            f.unlink()

    router_port = 18005
    router_log = Path(args.out).with_name("agent_fluxo_trial_router.log")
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
            print("[1/3] Waiting for llm-router -> live RustingStrata dashboard...", flush=True)
            wait_http(router_port, "/health", rt_proc, timeout_s=45)
            print("[2/3] Running Pi-style Go + Fluxo agentic app creation loop...", flush=True)

            messages: list[dict] = [
                {
                    "role": "system",
                    "content": (
                        "You are an autonomous Go backend coding agent. Use the tools (`write`, `read`, `edit`, `bash`) "
                        "to build the requested Go REST API with `github.com/leviantech/fluxo` and verify `go test -v ./...` passes."
                    ),
                },
                {"role": "user", "content": TASK_PROMPT},
            ]

            turns = []
            tool_counts: dict[str, int] = {}
            total_prompt_tok = 0
            total_comp_tok = 0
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
            passed = verify.returncode == 0 and any(f.endswith("_test.go") for f in files_created)
            print(
                f"  Verified={passed} | files={files_created} | wall={wall_s}s | turns={len(turns)} | tools={tool_counts}",
                flush=True,
            )

            report = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "framework": "github.com/leviantech/fluxo v0.4.0",
                "backend_url": args.backend_url,
                "guardrail_mode": "block",
                "guardrail_blocks": guardrail_blocks,
                "passed_independent_verification": passed,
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
            print(f"Saved Go+Fluxo benchmark report to {out_path}", flush=True)
            return 0 if passed else 1
        finally:
            rt_proc.terminate()
            try:
                rt_proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                rt_proc.kill()


if __name__ == "__main__":
    sys.exit(main())

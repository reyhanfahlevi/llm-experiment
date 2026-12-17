"""
Autonomous Qwen4 Frontend Builder for the Go + fluxo Project & Issue Tracker.
Builds a modern, dark-mode Web UI (frontend/index.html, frontend/style.css, frontend/app.js)
and mounts it on `fluxo.App` at `/ui` via `app.Mount("/ui", ...)`.
Runs live on RustingStrata 128K dashboard (http://127.0.0.1:8080) via llm-router guardrail.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from run_agent_fluxo_bench import PROFILES_DIR, ROUTER_EXE, TOOLS, exec_tool, post_chat, wait_http

FE_PROMPT = """Build a sleek, modern, dark-mode **Web Frontend** for the Go + `github.com/leviantech/fluxo` Project & Issue Tracker in this workspace, and serve it directly from the Go server!

### Requirements:
1. Create `frontend/index.html`, `frontend/style.css`, and `frontend/app.js` (pure vanilla HTML/CSS/JS — zero build step, zero npm needed):
   - **Modern Dark Dashboard UI**: clean sidebar for Projects + API Key selector (`dev-admin-key` / `dev-user-key` persisted in `localStorage`), top header with live Metrics pills (`Total Requests`, `Avg Latency`, link to `/docs` Swagger UI, Export JSON button), and main workspace tabs:
     - **Issues Board / List**: create issue modal/form (title, description, priority `low|medium|high|critical`, assignee, milestone), status/priority/search filters, inline status quick-change (`open` / `in_progress` / `review` / `done`), issue detail drawer with Comments (list & add comment), and delete button.
     - **Milestones**: create milestone (title, due date), list milestones with live progress bar (`GET /api/v1/milestones/:id/progress`).
     - **Webhooks**: create & list project webhooks (admin key).
     - **Live Activity Feed (SSE)**: connects to `/api/v1/events` (using `fetch` stream with `X-API-Key` header since native `EventSource` can't send custom headers) and displays real-time audit events!
   - Handle errors gracefully with toast notifications.
2. Update `app.go`:
   - Mount the static frontend folder at `/ui` using `fluxo`'s built-in `app.Mount`:
     `app.Mount("/ui", http.StripPrefix("/ui", http.FileServer(http.Dir("frontend"))))`
   - Also read `app.go` first so you keep all existing routes intact!
3. Run `go build -o fluxo-tracker.exe .` via `bash` to confirm the Go app compiles cleanly with the mounted `/ui` frontend!
4. Start by reading `app.go` and `models.go` on Turn 1, then immediately write `frontend/index.html`, `frontend/style.css`, `frontend/app.js`, and update `app.go`.
"""


def main() -> int:
    workdir = Path(r"D:\Project\llm-experiments\benchmarks\agent_fluxo_trial")
    out_path = Path(r"D:\Project\llm-experiments\benchmarks\agent_fluxo_fe_report.json")
    router_port = 18009
    router_log = out_path.with_name("agent_fluxo_fe_router.log")
    active_profile = Path(os.environ.get("LOCALAPPDATA", "")) / "rusting_strata" / "profile-qwen4exp-40x256-912.f32"

    router_env = os.environ.copy()
    router_env.update(
        {
            "ROUTER_ADDR": f"127.0.0.1:{router_port}",
            "FAST_BACKEND_URL": "http://127.0.0.1:8080",
            "HEAVY_BACKEND_URL": "http://127.0.0.1:8080",
            "EXPERT_PROFILES_DIR": str(PROFILES_DIR),
            "ACTIVE_EXPERT_PROFILE": str(active_profile),
            "HEAVY_MODEL_FILE": "Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf",
            "INITIAL_EXPERT_PROFILE": "coding-web",
            "AUTO_SWITCH_PROFILE": "false",
            "GUARDRAIL_MODE": "block",
        }
    )

    with router_log.open("w", encoding="utf-8") as f_rt:
        rt_proc = subprocess.Popen([str(ROUTER_EXE)], stdout=f_rt, stderr=subprocess.STDOUT, env=router_env)
        try:
            wait_http(router_port, "/health", rt_proc, timeout_s=45)
            print("[RUN] Qwen4 autonomous Frontend Builder (live on 128K dashboard)...", flush=True)

            messages: list[dict] = [
                {
                    "role": "system",
                    "content": "You are an autonomous full-stack web developer. Build a polished vanilla HTML/CSS/JS frontend for the Go fluxo API, mount it at /ui in app.go, and verify `go build -o fluxo-tracker.exe .` succeeds.",
                },
                {"role": "user", "content": FE_PROMPT},
            ]

            turns = []
            tool_counts: dict[str, int] = {}
            total_prompt_tok = 0
            total_comp_tok = 0
            t_start = time.perf_counter()

            for turn_idx in range(1, 15):
                resp, hdrs, elapsed = post_chat(
                    router_port,
                    {
                        "model": "heavy-35b",
                        "messages": messages,
                        "tools": TOOLS,
                        "tool_choice": "auto",
                        "max_tokens": 12288,
                        "temperature": 0.25,
                        "chat_template_kwargs": {"enable_thinking": False},
                    },
                )
                usage = resp.get("usage") or {}
                ptok = int(usage.get("prompt_tokens") or 0)
                ctok = int(usage.get("completion_tokens") or 0)
                total_prompt_tok += ptok
                total_comp_tok += ctok

                g_status = hdrs.get("x-guardrail-status", "NONE")
                choice = resp["choices"][0]
                msg = choice["message"]
                finish_reason = choice.get("finish_reason")
                tool_calls = msg.get("tool_calls") or []
                tps = round(ctok / elapsed, 2) if elapsed > 0 and ctok > 0 else 0.0
                print(
                    f"  fe-turn {turn_idx:02d}: finish={finish_reason} | tools={len(tool_calls)} "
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
                            "tool_call_id": tc.get("id", f"call_fe_{turn_idx}"),
                            "name": fn_name,
                            "content": tool_out,
                        }
                    )

            wall_s = round(time.perf_counter() - t_start, 2)
            build = subprocess.run(["go", "build", "-o", "fluxo-tracker.exe", "."], cwd=str(workdir), capture_output=True, text=True, timeout=60)
            fe_files = [
                p.name for p in (workdir / "frontend").glob("*") if p.is_file()
            ] if (workdir / "frontend").exists() else []
            passed = build.returncode == 0 and "index.html" in fe_files
            print(f"  FE Verified={passed} | fe_files={fe_files} | wall={wall_s}s | turns={len(turns)} | tools={tool_counts}", flush=True)
            report = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "passed_build": passed,
                "frontend_files": fe_files,
                "total_turns": len(turns),
                "tool_counts": tool_counts,
                "total_prompt_tokens": total_prompt_tok,
                "total_completion_tokens": total_comp_tok,
                "wall_clock_s": wall_s,
                "turns": turns,
                "build_output": (build.stdout + "\n" + build.stderr).strip(),
            }
            out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
            return 0 if passed else 1
        finally:
            rt_proc.terminate()
            try:
                rt_proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                rt_proc.kill()


if __name__ == "__main__":
    sys.exit(main())

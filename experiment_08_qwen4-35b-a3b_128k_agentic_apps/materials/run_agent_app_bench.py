"""
Pi-style Agentic App Creation Benchmark (via llm-router + guardrail -> RustingStrata Qwen4-35B-A3B CUDA 64K).

Implements Pi Coding Agent's core tool loop (`read`, `write`, `edit`, `bash`) over
OpenAI `/v1/chat/completions` (`openai-completions`), asks the model to build and
test a complete Python stdlib REST API + SQLite app in an isolated directory, and
measures turns, tool-call success, guardrail status, tokens, tok/s, and final test pass rate.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PYTHON_EXE = Path(r"D:\Project\llm-experiments\.venv-eval\Scripts\python.exe")
ROUTER_EXE = Path(r"D:\Project\llm-experiments\router\target\release\llm-router.exe")
PROFILES_DIR = Path(r"D:\Project\llm-experiments\profiles\qwen4-35b-a3b")
RS_EXE = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "RustingStrata" / "rustingstrata.exe"
DEFAULT_MODEL = r"D:\Project\llm-experiments\models\Qwen4-35B-A3B-UD-IQ4_XS\UD-IQ4_XS\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
DEFAULT_MTP = r"D:\Project\llm-experiments\models\Qwen4-35B-A3B-UD-IQ4_XS\mtp-Qwen4-35B-A3B-Q4_K_M.gguf"

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "write",
            "description": "Write or overwrite a file in the project workspace.",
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
            "description": "Read a file from the project workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path inside workspace"},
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
            "description": "Run a shell command inside the project workspace (use python for tests).",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Command to execute"},
                },
                "required": ["command"],
            },
        },
    },
]

TASK_PROMPT = f"""Create a complete, clean mini web API app in the current workspace directory using ONLY Python 3 standard library (`http.server`, `sqlite3`, `json`, `urllib`, `unittest`, `threading`).

Requirements:
1. `app.py`:
   - SQLite-backed Task Tracker REST API (`TaskStore` class + `create_server(host, port, db_path)` factory function).
   - Endpoints:
     - `GET /health` -> 200 `{{"status": "ok"}}`
     - `GET /tasks` -> 200 list of tasks (optional `?done=true|false` filter)
     - `POST /tasks` -> 201 create task (`title` required non-empty string, optional `priority` in `low|medium|high` default `medium`); return 400 on invalid JSON or empty title.
     - `PATCH /tasks/<id>` -> 200 update `title`, `done`, or `priority`; return 404 if not found.
     - `DELETE /tasks/<id>` -> 200 `{{"deleted": true, "id": <id>}}`; return 404 if not found.
2. `test_app.py`:
   - `unittest.TestCase` suite that spins up `create_server("127.0.0.1", 0, tmp_db)` in a background thread and tests `/health`, `POST /tasks`, validation 400, `GET /tasks` + `?done=` filter, `PATCH /tasks/<id>`, `DELETE /tasks/<id>`, and 404 handling.
3. `README.md`:
   - Concise usage instructions and endpoint table.
4. Run the test suite using the `bash` tool with `"{PYTHON_EXE}" -m unittest discover -v` and confirm every test passes before giving your final summary.
"""


def wait_http(port: int, path: str, proc: subprocess.Popen, timeout_s: int = 180) -> None:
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
            time.sleep(1.0)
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
                timeout=60,
            )
            out = (res.stdout or "") + (res.stderr or "")
            return f"exit_code={res.returncode}\n{out[-3000:]}"
        return f"ERROR: unknown tool {name}"
    except Exception as exc:
        return f"ERROR: {exc}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Pi-style agentic app creation benchmark.")
    parser.add_argument("--model-path", default=DEFAULT_MODEL)
    parser.add_argument("--mtp-model", default=DEFAULT_MTP)
    parser.add_argument("--backend", choices=["cuda", "vulkan"], default="cuda")
    parser.add_argument("--existing-backend-url", default="", help="Reuse an already-running RustingStrata URL (e.g. http://127.0.0.1:8080)")
    parser.add_argument("--max-turns", type=int, default=14)
    parser.add_argument("--workdir", default=r"D:\Project\llm-experiments\benchmarks\agent_app_trial")
    parser.add_argument("--out", default=r"D:\Project\llm-experiments\benchmarks\agent_app_trial_report.json")
    args = parser.parse_args()

    workdir = Path(args.workdir)
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True, exist_ok=True)

    # Set coding-backend profile before starting RustingStrata
    active_profile = Path(os.environ.get("LOCALAPPDATA", "")) / "rusting_strata" / "profile-qwen4exp-40x256-912.f32"
    src_profile = PROFILES_DIR / "coding-backend.f32"
    if src_profile.exists():
        shutil.copy2(src_profile, active_profile)

    rs_env = os.environ.copy()
    nvrtc_bin = Path(r"D:\Project\llm-experiments\tools\nvrtc\nvidia\cuda_nvrtc\bin")
    if args.backend == "cuda" and nvrtc_bin.exists():
        rs_env["PATH"] = f"{nvrtc_bin};{rs_env.get('PATH', '')}"

    backend_port = 18084
    router_port = 18004
    rs_log = Path(args.out).with_name("agent_app_trial_rs.log")
    router_log = Path(args.out).with_name("agent_app_trial_router.log")

    reuse_backend = bool(args.existing_backend_url.strip())
    backend_url = args.existing_backend_url.strip().rstrip("/") if reuse_backend else f"http://127.0.0.1:{backend_port}"

    rs_cmd = [
        str(RS_EXE),
        "serve",
        "--model", args.model_path,
        "--mtp-model", args.mtp_model,
        "--mtp", "2",
        "--gpu",
        "--backend", args.backend,
        "--addr", f"127.0.0.1:{backend_port}",
        "--ctx", "65536",
        "--kv", "q4",
        "--vram-margin", "750",
        "--think", "false",
        "--spec-type", "ngram-map-k",
        "--temp", "0.3", "--top-p", "0.85", "--top-k", "20",
        "--presence-penalty", "1.0", "--dry-multiplier", "0.8", "--force-sampling",
    ]

    router_env = os.environ.copy()
    router_env.update(
        {
            "ROUTER_ADDR": f"127.0.0.1:{router_port}",
            "FAST_BACKEND_URL": backend_url,
            "HEAVY_BACKEND_URL": backend_url,
            "EXPERT_PROFILES_DIR": str(PROFILES_DIR),
            "ACTIVE_EXPERT_PROFILE": str(active_profile),
            "HEAVY_MODEL_FILE": Path(args.model_path).name,
            "INITIAL_EXPERT_PROFILE": "coding-backend",
            "AUTO_SWITCH_PROFILE": "false",
            "GUARDRAIL_MODE": "block",
        }
    )

    with rs_log.open("w", encoding="utf-8") as f_rs, router_log.open("w", encoding="utf-8") as f_rt:
        rs_proc = None if reuse_backend else subprocess.Popen(rs_cmd, stdout=f_rs, stderr=subprocess.STDOUT, env=rs_env)
        rt_proc = subprocess.Popen([str(ROUTER_EXE)], stdout=f_rt, stderr=subprocess.STDOUT, env=router_env)
        try:
            print("[1/3] Waiting for RustingStrata + llm-router...", flush=True)
            if rs_proc is not None:
                wait_http(backend_port, "/v1/models", rs_proc, timeout_s=180)
            wait_http(router_port, "/health", rt_proc, timeout_s=45)
            print("[2/3] Running Pi-style agentic app creation loop...", flush=True)

            messages: list[dict] = [
                {
                    "role": "system",
                    "content": (
                        "You are an autonomous coding agent. Use the provided tools (`write`, `read`, `edit`, `bash`) "
                        "to build the requested application and verify all unit tests pass before finishing."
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
            print("[3/3] Independent verification of generated app...", flush=True)
            verify = subprocess.run(
                [str(PYTHON_EXE), "-m", "unittest", "discover", "-v"],
                cwd=str(workdir),
                capture_output=True,
                text=True,
                timeout=30,
            )
            files_created = sorted(str(p.relative_to(workdir)) for p in workdir.rglob("*") if p.is_file())
            passed = verify.returncode == 0 and "app.py" in files_created and "test_app.py" in files_created
            print(
                f"  Verified={passed} | files={files_created} | wall={wall_s}s | turns={len(turns)} | tools={tool_counts}",
                flush=True,
            )

            report = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "model_path": args.model_path,
                "backend": args.backend,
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
            print(f"Saved agent benchmark report to {out_path}", flush=True)
            return 0 if passed else 1
        finally:
            for p in (rt_proc, rs_proc):
                if p is None:
                    continue
                p.terminate()
                try:
                    p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    p.kill()


if __name__ == "__main__":
    sys.exit(main())

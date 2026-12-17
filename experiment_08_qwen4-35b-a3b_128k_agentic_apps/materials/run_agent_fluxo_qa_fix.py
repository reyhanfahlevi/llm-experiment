"""
Pure autonomous Qwen4 QA debug & fix continuation (zero hints).
Runs `go test -v ./...`, lets Qwen4 diagnose and fix all failures itself, rebuild, and write QA_REPORT.md.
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

FIX_PROMPT = """Run `go test -v ./...` using `bash`, fix the remaining unused imports and compile/test errors (e.g. in `export.go` and `handlers_*.go`), re-run `go test -v ./...` until 100% PASS (exit code 0), verify `/docs` includes `/api/v1/projects`, run `go build -o fluxo-tracker.exe .`, and write `QA_REPORT.md`!
"""


def main() -> int:
    workdir = Path(r"D:\Project\llm-experiments\benchmarks\agent_fluxo_trial")
    out_path = Path(r"D:\Project\llm-experiments\benchmarks\agent_fluxo_qa_pure_qwen4_report.json")
    router_port = 18008
    router_log = out_path.with_name("agent_fluxo_qa_fix_router.log")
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
            "INITIAL_EXPERT_PROFILE": "coding-backend",
            "AUTO_SWITCH_PROFILE": "false",
            "GUARDRAIL_MODE": "block",
        }
    )

    with router_log.open("w", encoding="utf-8") as f_rt:
        rt_proc = subprocess.Popen([str(ROUTER_EXE)], stdout=f_rt, stderr=subprocess.STDOUT, env=router_env)
        try:
            wait_http(router_port, "/health", rt_proc, timeout_s=45)
            print("[RUN] Pure Qwen4 autonomous QA bug-fix loop (zero hints)...", flush=True)

            messages: list[dict] = [
                {
                    "role": "system",
                    "content": "You are an autonomous Go reliability engineer. Run tests, diagnose failures, edit the Go code until all tests pass, rebuild, and write QA_REPORT.md.",
                },
                {"role": "user", "content": FIX_PROMPT},
            ]

            turns = []
            tool_counts: dict[str, int] = {}
            total_prompt_tok = 0
            total_comp_tok = 0
            total_llm_s = 0.0
            t_start = time.perf_counter()

            for turn_idx in range(1, 17):
                resp, hdrs, elapsed = post_chat(
                    router_port,
                    {
                        "model": "heavy-35b",
                        "messages": messages,
                        "tools": TOOLS,
                        "tool_choice": "auto",
                        "max_tokens": 8192,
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
                choice = resp["choices"][0]
                msg = choice["message"]
                finish_reason = choice.get("finish_reason")
                tool_calls = msg.get("tool_calls") or []
                tps = round(ctok / elapsed, 2) if elapsed > 0 and ctok > 0 else 0.0
                print(
                    f"  fix-turn {turn_idx:02d}: finish={finish_reason} | tools={len(tool_calls)} "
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
                            "tool_call_id": tc.get("id", f"call_fix_{turn_idx}"),
                            "name": fn_name,
                            "content": tool_out,
                        }
                    )

            wall_s = round(time.perf_counter() - t_start, 2)
            verify = subprocess.run(["go", "test", "-v", "./..."], cwd=str(workdir), capture_output=True, text=True, timeout=90)
            passed = verify.returncode == 0
            print(f"  Pure Qwen4 Verified={passed} | wall={wall_s}s | turns={len(turns)} | tools={tool_counts}", flush=True)
            report = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "pure_qwen4_autonomous": True,
                "passed_verification": passed,
                "total_turns": len(turns),
                "tool_counts": tool_counts,
                "total_prompt_tokens": total_prompt_tok,
                "total_completion_tokens": total_comp_tok,
                "wall_clock_s": wall_s,
                "turns": turns,
                "verify_returncode": verify.returncode,
                "verify_output": (verify.stdout + "\n" + verify.stderr).strip(),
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

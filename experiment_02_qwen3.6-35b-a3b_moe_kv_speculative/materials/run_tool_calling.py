"""
Multi-Step Tool Calling Agent Loop Harness (OpenAI-compatible /v1/chat/completions).

Tests single tool execution, deterministic math offload, 2-step chained tool calls,
multi-entity comparison, and tool-free direct answering sequentially on:
  - Run A: Qwen3.5-9B-IQ4_XS via llama-server (CUDA, --jinja)
  - Run B: Qwen3.6-35B-A3B-UD-IQ4_XS via RustingStrata (Vulkan, --kv q8)
"""

from __future__ import annotations

import http.client
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BENCHMARK_DB = {
    "Qwen3.6-35B-A3B": {
        "quant": "UD-IQ4_XS",
        "size_gb": 16.51,
        "vram_plan_mb": 6368,
        "decode_tok_s": 36.50,
        "eval_score_48": 44,
    },
    "Qwen3.5-9B-IQ4_XS": {
        "quant": "IQ4_XS",
        "size_gb": 4.81,
        "vram_plan_mb": 5109,
        "decode_tok_s": 44.90,
        "eval_score_48": 34,
    },
    "Qwen3.5-9B-Q4_K_M": {
        "quant": "Q4_K_M",
        "size_gb": 5.23,
        "vram_plan_mb": 6048,
        "decode_tok_s": 41.55,
        "eval_score_48": 30,
    },
    "Qwen2.5-Coder-7B": {
        "quant": "Q4_K_M",
        "size_gb": 4.36,
        "vram_plan_mb": 5100,
        "decode_tok_s": 48.98,
        "eval_score_48": 19,
    },
}

INCIDENTS = {
    "INC-901": {
        "incident_id": "INC-901",
        "service": "payment-webhook",
        "severity": "P1",
        "root_cause": "Redis pool leak v2.14",
        "status": "mitigated by rollback to v2.13",
    },
    "INC-902": {
        "incident_id": "INC-902",
        "service": "search-indexer",
        "severity": "P2",
        "root_cause": "disk 94% utilization on shard-02",
        "status": "open",
    },
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "check_service_incident",
            "description": "Look up status, service name, severity, root cause, and mitigation of an incident ID like INC-901.",
            "parameters": {
                "type": "object",
                "properties": {
                    "incident_id": {"type": "string", "description": "Incident identifier, e.g. INC-901"}
                },
                "required": ["incident_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_invoice",
            "description": "Deterministically calculate invoice subtotal_before_discount, after_discount, tax_amount, and grand_total.",
            "parameters": {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "desc": {"type": "string"},
                                "qty": {"type": "number"},
                                "unit_price": {"type": "number"},
                            },
                            "required": ["desc", "qty", "unit_price"],
                        },
                    },
                    "discount_amount": {"type": "number"},
                    "tax_percent": {"type": "number"},
                },
                "required": ["items", "discount_amount", "tax_percent"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_benchmark_db",
            "description": "Query verified Phase 1 benchmark metrics (size_gb, vram_plan_mb, decode_tok_s, eval_score_48) for a model name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "model_name": {
                        "type": "string",
                        "description": "Model name, e.g. Qwen3.6-35B-A3B, Qwen3.5-9B-IQ4_XS, Qwen3.5-9B-Q4_K_M, or Qwen2.5-Coder-7B",
                    }
                },
                "required": ["model_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_gpu_vram_budget",
            "description": "Calculate whether a model + KV cache fits inside GPU VRAM after desktop overhead, and return remaining_gb.",
            "parameters": {
                "type": "object",
                "properties": {
                    "vram_total_gb": {"type": "number"},
                    "desktop_overhead_gb": {"type": "number"},
                    "model_size_gb": {"type": "number"},
                    "kv_cache_gb": {"type": "number"},
                },
                "required": ["vram_total_gb", "desktop_overhead_gb", "model_size_gb", "kv_cache_gb"],
            },
        },
    },
]


def execute_tool(name: str, args: dict) -> dict:
    if name == "check_service_incident":
        inc_id = str(args.get("incident_id", "")).strip().upper()
        return INCIDENTS.get(inc_id, {"error": f"Unknown incident_id: {inc_id}"})

    if name == "calculate_invoice":
        items = args.get("items") or []
        sub = sum(float(i["qty"]) * float(i["unit_price"]) for i in items)
        disc = float(args.get("discount_amount", 0))
        tax_pct = float(args.get("tax_percent", 0))
        after_disc = sub - disc
        tax_amt = after_disc * (tax_pct / 100.0)
        grand = after_disc + tax_amt
        return {
            "subtotal_before_discount": round(sub, 2),
            "after_discount": round(after_disc, 2),
            "tax_amount": round(tax_amt, 2),
            "grand_total": round(grand, 2),
        }

    if name == "query_benchmark_db":
        q = str(args.get("model_name", "")).strip()
        if q in BENCHMARK_DB:
            return {"model_name": q, **BENCHMARK_DB[q]}
        q_low = q.lower()
        for k, v in BENCHMARK_DB.items():
            if q_low in k.lower() or k.lower() in q_low:
                return {"model_name": k, **v}
        return {"error": f"Model '{q}' not found", "available": list(BENCHMARK_DB.keys())}

    if name == "get_gpu_vram_budget":
        total = float(args["vram_total_gb"])
        overhead = float(args["desktop_overhead_gb"])
        model_sz = float(args["model_size_gb"])
        kv = float(args["kv_cache_gb"])
        avail = round(total - overhead, 2)
        needed = round(model_sz + kv, 2)
        rem = round(avail - needed, 2)
        return {
            "available_gb": avail,
            "total_needed_gb": needed,
            "fits_in_vram": rem >= 0,
            "remaining_gb": rem,
        }

    return {"error": f"Unknown tool: {name}"}


SCENARIOS = [
    {
        "id": "tc-01-incident",
        "prompt": "Apa status dan mitigasi terbaru untuk insiden INC-901? Jawab singkat dalam Bahasa Indonesia.",
        "check": lambda calls, text: (
            any(c["name"] == "check_service_incident" for c in calls)
            and "payment-webhook" in text.lower()
            and "v2.13" in text.lower()
        ),
    },
    {
        "id": "tc-02-invoice-math",
        "prompt": (
            "Hitung total tagihan akhir (`grand_total`) secara akurat memakai tool kalkulator invoice: "
            "2 bulan Sewa Server Dedicated @ 1.500.000 dan 3 unit Tambahan IP Publik @ 100.000, "
            "diskon 200.000, dan PPN 11% (dihitung setelah diskon)."
        ),
        "check": lambda calls, text: (
            any(c["name"] == "calculate_invoice" for c in calls)
            and ("3441000" in text or "3.441.000" in text or "3,441,000" in text)
        ),
    },
    {
        "id": "tc-03-chain-vram",
        "prompt": (
            "Cek ukuran model Qwen3.5-9B-IQ4_XS di benchmark DB lalu hitung apakah muat di "
            "RTX 4060 8 GB (desktop overhead 1.2 GB, KV cache 0.5 GB) beserta sisa VRAM-nya."
        ),
        "check": lambda calls, text: (
            [c["name"] for c in calls] == ["query_benchmark_db", "get_gpu_vram_budget"]
            and ("1.49" in text or "1,49" in text)
            and "muat" in text.lower()
        ),
    },
    {
        "id": "tc-04-multi-compare",
        "prompt": (
            "Bandingkan skor eval dan decode tok/s antara Qwen3.6-35B-A3B dan Qwen3.5-9B-IQ4_XS "
            "dari benchmark DB. Sebutkan angka pastinya."
        ),
        "check": lambda calls, text: (
            sum(1 for c in calls if c["name"] == "query_benchmark_db") >= 2
            and "44" in text
            and "34" in text
        ),
    },
    {
        "id": "tc-05-no-tool",
        "prompt": "Jelaskan singkat dalam 2 kalimat apa perbedaan Prefill dan Decode pada LLM.",
        "check": lambda calls, text: len(calls) == 0 and len(text.strip()) > 30,
    },
]


def wait_server(port: int, proc: subprocess.Popen, engine: str, log_path: Path, timeout_s: int = 180) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            tail = log_path.read_text(encoding="utf-8", errors="replace")[-1200:]
            raise RuntimeError(f"{engine} exited code {proc.returncode}:\n{tail}")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("GET", "/v1/models")
            resp = conn.getresponse()
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status == 200:
                if engine == "rustingstrata":
                    txt = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
                    if "] loaded " in txt:
                        return
                else:
                    if json.loads(body).get("data"):
                        return
        except Exception:
            pass
        finally:
            conn.close()
        time.sleep(1.5)
    raise TimeoutError(f"Timed out waiting for {engine} on port {port}")


def post_chat(port: int, model_label: str, messages: list[dict]) -> dict:
    payload = json.dumps(
        {
            "model": model_label,
            "messages": messages,
            "tools": TOOLS,
            "tool_choice": "auto",
            "temperature": 0.0,
            "max_tokens": 512,
            "stream": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }
    ).encode("utf-8")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=240)
    try:
        conn.request("POST", "/v1/chat/completions", body=payload, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status}: {raw}")
        return json.loads(raw)
    finally:
        conn.close()


def run_agent_scenario(port: int, model_label: str, scenario: dict, max_turns: int = 5) -> dict:
    messages: list[dict] = [
        {
            "role": "system",
            "content": (
                "Anda adalah asisten engineering yang akurat. Gunakan tool yang tersedia "
                "jika data atau perhitungan eksternal diperlukan. Jawab langsung jika tidak butuh tool."
            ),
        },
        {"role": "user", "content": scenario["prompt"]},
    ]
    tool_trace: list[dict] = []
    t0 = time.perf_counter()
    final_text = ""

    for turn in range(1, max_turns + 1):
        resp = post_chat(port, model_label, messages)
        msg = resp["choices"][0]["message"]
        tcalls = msg.get("tool_calls") or []
        if not tcalls:
            final_text = (msg.get("content") or "").strip()
            break

        messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": tcalls})
        for tc in tcalls:
            fn = tc["function"]["name"]
            raw_args = tc["function"].get("arguments") or "{}"
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            except json.JSONDecodeError:
                parsed_args = {}
            out = execute_tool(fn, parsed_args)
            tool_trace.append({"turn": turn, "name": fn, "args": parsed_args, "output": out})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.get("id", f"call_{turn}_{fn}"),
                    "name": fn,
                    "content": json.dumps(out, ensure_ascii=False),
                }
            )
    elapsed = round(time.perf_counter() - t0, 3)
    passed = bool(scenario["check"](tool_trace, final_text))
    return {
        "id": scenario["id"],
        "passed": passed,
        "elapsed_s": elapsed,
        "tool_calls_count": len(tool_trace),
        "tool_trace": tool_trace,
        "final_response": final_text,
    }


def main() -> int:
    llama_srv = r"D:\Project\llm-experiments\tools\llama.cpp\llama-server.exe"
    rs_exe = str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "RustingStrata" / "rustingstrata.exe")
    port = 8088

    configs = [
        (
            "qwen3.5-9b-iq4xs_llama-cuda",
            "llama",
            [
                llama_srv, "-m", r"D:\Project\llm-experiments\models\Qwen3.5-9B-IQ4_XS.gguf",
                "--host", "127.0.0.1", "--port", str(port), "-ngl", "99", "-fa", "1", "-c", "8192",
                "--jinja", "--reasoning", "off", "--reasoning-budget", "0",
            ],
        ),
        (
            "qwen3.6-35b-a3b_rs-vulkan",
            "rustingstrata",
            [
                rs_exe, "serve", "--model", r"D:\Project\llm-experiments\models\Qwen3.6-35B-A3B-UD-IQ4_XS.gguf",
                "--gpu", "--backend", "vulkan", "--addr", f"127.0.0.1:{port}", "--ctx", "8192",
                "--kv", "q8", "--vram-margin", "800", "--think", "false",
            ],
        ),
    ]

    output: dict = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "runs": {}}
    for label, engine, cmd in configs:
        log_path = Path(rf"D:\Project\llm-experiments\benchmarks\server_toolcall_{label}.log")
        print(f"\n=== Tool Calling Run: {label} ===", flush=True)
        with log_path.open("w", encoding="utf-8") as lf:
            proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
            try:
                wait_server(port, proc, engine, log_path, timeout_s=180)
                scen_results = []
                for sc in SCENARIOS:
                    res = run_agent_scenario(port, label, sc)
                    print(
                        f"  [{sc['id']}] pass={res['passed']} calls={res['tool_calls_count']} "
                        f"dt={res['elapsed_s']}s | tools={[t['name'] for t in res['tool_trace']]}",
                        flush=True,
                    )
                    scen_results.append(res)
                output["runs"][label] = {
                    "score": f"{sum(1 for r in scen_results if r['passed'])}/{len(scen_results)}",
                    "passed": sum(1 for r in scen_results if r["passed"]),
                    "total": len(scen_results),
                    "scenarios": scen_results,
                }
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                time.sleep(2)

    out_path = Path(r"D:\Project\llm-experiments\benchmarks\phase2_tool_calling.json")
    out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved tool calling results to {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

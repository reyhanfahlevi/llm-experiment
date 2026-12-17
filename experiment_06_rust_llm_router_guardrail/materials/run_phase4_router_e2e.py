"""
Phase 4 Live End-to-End Router Benchmark (Rust axum + ort + llama-server CUDA).

Starts:
  1. llama-server.exe (Qwen3.5-9B-IQ4_XS, CUDA) on 127.0.0.1:8081 (Fast backend)
  2. llm-router.exe (axum + ort multilingual-e5-small INT8) on 127.0.0.1:8000

Executes 6 live E2E checks:
  1. GET /health (verify 384-dim ONNX embedder)
  2. POST /v1/route dry-run across 5 diverse prompts (fast vs heavy)
  3. Cold live LLM query (MISS -> populates semantic cache)
  4. Indonesian paraphrase query (HIT -> ~10-25ms, ~100x faster!)
  5. Numerical Guard Safety Test (PPN 11% of 1.000.000 vs 10.000.000 -> BYPASS_NUMERIC_GUARD!)
  6. Constrained JSON Schema through router -> fast llama-cuda -> 100% valid schema
  7. GET /v1/stats telemetry -> saved to phase4_router_e2e.json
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

from jsonschema import Draft202012Validator


def wait_http_ok(port: int, path: str, proc: subprocess.Popen, log_path: Path, name: str, timeout_s: int = 120) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            tail = log_path.read_text(encoding="utf-8", errors="replace")[-1200:]
            raise RuntimeError(f"{name} exited code {proc.returncode}:\n{tail}")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("GET", path)
            resp = conn.getresponse()
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status == 200:
                data = json.loads(body)
                if path != "/v1/models" or data.get("data"):
                    return data
        except Exception:
            pass
        finally:
            conn.close()
        time.sleep(1.0)
    raise TimeoutError(f"Timed out waiting for {name} on port {port}{path}")


def http_json(port: int, method: str, path: str, payload: dict | None = None) -> tuple[int, dict, dict, float]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=180)
    body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    t0 = time.perf_counter()
    try:
        conn.request(method, path, body=body_bytes, headers=headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, hdrs, json.loads(raw), dt_ms
    finally:
        conn.close()


def main() -> int:
    llama_srv = r"D:\Project\llm-experiments\tools\llama.cpp\llama-server.exe"
    router_exe = r"D:\Project\llm-experiments\router\target\release\llm-router.exe"
    m_9b = r"D:\Project\llm-experiments\models\Qwen3.5-9B-IQ4_XS.gguf"
    embed_dir = r"D:\Project\llm-experiments\models\embeddings\multilingual-e5-small"

    llama_port = 8081
    router_port = 8000
    llama_log = Path(r"D:\Project\llm-experiments\benchmarks\server_phase4_llama9b.log")
    router_log = Path(r"D:\Project\llm-experiments\benchmarks\server_phase4_router.log")

    llama_cmd = [
        llama_srv, "-m", m_9b, "--host", "127.0.0.1", "--port", str(llama_port),
        "-ngl", "99", "-fa", "1", "-c", "4096", "--jinja",
        "--reasoning", "off", "--reasoning-budget", "0",
    ]
    router_env = os.environ.copy()
    router_env["ROUTER_ADDR"] = f"127.0.0.1:{router_port}"
    router_env["FAST_BACKEND_URL"] = f"http://127.0.0.1:{llama_port}"
    router_env["HEAVY_BACKEND_URL"] = "http://127.0.0.1:8082"
    router_env["EMBED_MODEL_DIR"] = embed_dir
    router_env["CACHE_THRESHOLD"] = "0.88"

    report: dict = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "checks": {}}

    with llama_log.open("w", encoding="utf-8") as lf, router_log.open("w", encoding="utf-8") as rf:
        p_llama = subprocess.Popen(llama_cmd, stdout=lf, stderr=subprocess.STDOUT)
        p_router = None
        try:
            wait_http_ok(llama_port, "/v1/models", p_llama, llama_log, "llama-server", timeout_s=120)
            print("Fast backend (Qwen3.5-9B CUDA) ready on :8081", flush=True)

            p_router = subprocess.Popen([router_exe], env=router_env, stdout=rf, stderr=subprocess.STDOUT)
            health = wait_http_ok(router_port, "/health", p_router, router_log, "llm-router", timeout_s=60)
            print(f"Rust Router ready on :8000 -> {health}", flush=True)
            report["checks"]["health"] = {"passed": health.get("status") == "ok" and health.get("embedding_dim") == 384, "data": health}

            # 2. Dry-run routing policy (5 cases)
            route_cases = [
                ("json_schema_fast", {"model": "router-auto", "response_format": {"type": "json_schema"}, "messages": [{"role": "user", "content": "Refactor rust code"}]}, "fast"),
                ("refactor_heavy", {"model": "router-auto", "messages": [{"role": "user", "content": "Tolong refactor handler Go ini"}]}, "heavy"),
                ("short_fast", {"model": "router-auto", "messages": [{"role": "user", "content": "Halo, apa kabar?"}]}, "fast"),
                ("long_heavy", {"model": "router-auto", "messages": [{"role": "user", "content": "x" * 450}]}, "heavy"),
                ("override_heavy", {"model": "heavy-35b", "messages": [{"role": "user", "content": "Tes singkat"}]}, "heavy"),
            ]
            route_out = []
            for cid, body, expected in route_cases:
                st, _, data, dt_ms = http_json(router_port, "POST", "/v1/route", body)
                ok = st == 200 and data.get("target") == expected
                print(f"  [route:{cid}] target={data.get('target')} expected={expected} ok={ok} embed_ms={data.get('embed_ms')}", flush=True)
                route_out.append({"id": cid, "expected": expected, "passed": ok, "elapsed_ms": dt_ms, "response": data})
            report["checks"]["dry_run_routing"] = {
                "score": f"{sum(1 for r in route_out if r['passed'])}/{len(route_out)}",
                "passed": all(r["passed"] for r in route_out),
                "cases": route_out,
            }

            # 3. Cold live query (populates semantic cache)
            q_cold = "Jelaskan singkat dalam 2 kalimat apa fungsi KV Cache pada GPU saat menjalankan LLM."
            st1, h1, d1, ms1 = http_json(
                router_port,
                "POST",
                "/v1/chat/completions",
                {
                    "model": "router-auto",
                    "messages": [{"role": "user", "content": q_cold}],
                    "temperature": 0.0,
                    "max_tokens": 128,
                    "stream": False,
                    "chat_template_kwargs": {"enable_thinking": False},
                },
            )
            txt1 = ((d1.get("choices") or [{}])[0].get("message") or {}).get("content", "").strip()
            cold_ok = st1 == 200 and h1.get("x-router-cache") == "MISS" and h1.get("x-router-target") == "fast" and len(txt1) > 20
            print(f"  [cold_query] status={st1} cache={h1.get('x-router-cache')} target={h1.get('x-router-target')} latency={ms1}ms", flush=True)
            report["checks"]["cold_query"] = {
                "passed": cold_ok,
                "latency_ms": ms1,
                "cache": h1.get("x-router-cache"),
                "target": h1.get("x-router-target"),
                "embed_ms": h1.get("x-router-embed-ms"),
                "reply_preview": txt1[:200],
            }

            # 4. Indonesian Paraphrase Semantic Cache HIT
            q_para = "Apa kegunaan KV Cache di GPU ketika menjalankan model LLM? Jawab 2 kalimat saja."
            st2, h2, d2, ms2 = http_json(
                router_port,
                "POST",
                "/v1/chat/completions",
                {
                    "model": "router-auto",
                    "messages": [{"role": "user", "content": q_para}],
                    "temperature": 0.0,
                    "max_tokens": 128,
                    "stream": False,
                    "chat_template_kwargs": {"enable_thinking": False},
                },
            )
            txt2 = ((d2.get("choices") or [{}])[0].get("message") or {}).get("content", "").strip()
            hit_ok = st2 == 200 and h2.get("x-router-cache") == "HIT" and txt2 == txt1
            speedup = round(ms1 / max(ms2, 0.1), 1)
            print(
                f"  [paraphrase_hit] status={st2} cache={h2.get('x-router-cache')} "
                f"sim={h2.get('x-router-similarity')} latency={ms2}ms (speedup={speedup}x!)",
                flush=True,
            )
            report["checks"]["semantic_cache_hit"] = {
                "passed": hit_ok,
                "latency_ms": ms2,
                "speedup_x": speedup,
                "cache": h2.get("x-router-cache"),
                "similarity": h2.get("x-router-similarity"),
                "embed_ms": h2.get("x-router-embed-ms"),
            }

            # 5. Numerical Guard Safety Test (1.000.000 vs 10.000.000)
            st3a, h3a, d3a, ms3a = http_json(
                router_port,
                "POST",
                "/v1/chat/completions",
                {
                    "model": "router-auto",
                    "messages": [{"role": "user", "content": "Berapa PPN 11% dari 1.000.000 rupiah? Jawab angka pastinya."}],
                    "temperature": 0.0,
                    "max_tokens": 160,
                    "stream": False,
                    "chat_template_kwargs": {"enable_thinking": False},
                },
            )
            txt3a = ((d3a.get("choices") or [{}])[0].get("message") or {}).get("content", "").strip()

            st3b, h3b, d3b, ms3b = http_json(
                router_port,
                "POST",
                "/v1/chat/completions",
                {
                    "model": "router-auto",
                    "messages": [{"role": "user", "content": "Berapa PPN 11% dari 10.000.000 rupiah? Jawab angka pastinya."}],
                    "temperature": 0.0,
                    "max_tokens": 160,
                    "stream": False,
                    "chat_template_kwargs": {"enable_thinking": False},
                },
            )
            txt3b = ((d3b.get("choices") or [{}])[0].get("message") or {}).get("content", "").strip()
            guard_ok = (
                st3b == 200
                and h3b.get("x-router-cache") == "BYPASS_NUMERIC_GUARD"
                and ("1.100.000" in txt3b or "1100000" in txt3b or "1,100,000" in txt3b)
            )
            print(
                f"  [numeric_guard] cache={h3b.get('x-router-cache')} sim={h3b.get('x-router-similarity')} "
                f"ok={guard_ok} | ans_1m={txt3a[:60]!r} | ans_10m={txt3b[:60]!r}",
                flush=True,
            )
            report["checks"]["numeric_guard"] = {
                "passed": guard_ok,
                "cache_10m": h3b.get("x-router-cache"),
                "similarity_10m": h3b.get("x-router-similarity"),
                "latency_1m_ms": ms3a,
                "latency_10m_ms": ms3b,
                "answer_1m": txt3a,
                "answer_10m": txt3b,
            }

            # 6. Constrained JSON via Router
            schema = {
                "type": "object",
                "additionalProperties": False,
                "required": ["service", "port", "healthy"],
                "properties": {
                    "service": {"type": "string"},
                    "port": {"type": "integer"},
                    "healthy": {"type": "boolean"},
                },
            }
            st4, h4, d4, ms4 = http_json(
                router_port,
                "POST",
                "/v1/chat/completions",
                {
                    "model": "router-auto",
                    "messages": [{"role": "user", "content": "Ekstrak: service llm-router berjalan di port 8000 dan status healthy true."}],
                    "temperature": 0.0,
                    "max_tokens": 96,
                    "stream": False,
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {"name": "svc_status", "strict": True, "schema": schema},
                    },
                    "chat_template_kwargs": {"enable_thinking": False},
                },
            )
            txt4 = ((d4.get("choices") or [{}])[0].get("message") or {}).get("content", "").strip()
            try:
                parsed4 = json.loads(txt4)
                j4_ok = len(list(Draft202012Validator(schema).iter_errors(parsed4))) == 0
            except Exception:
                parsed4 = None
                j4_ok = False
            print(f"  [constrained_json] target={h4.get('x-router-target')} valid={j4_ok} latency={ms4}ms out={txt4}", flush=True)
            report["checks"]["constrained_json"] = {
                "passed": st4 == 200 and h4.get("x-router-target") == "fast" and j4_ok,
                "target": h4.get("x-router-target"),
                "latency_ms": ms4,
                "parsed": parsed4,
            }

            # 7. Router telemetry stats
            _, _, stats, _ = http_json(router_port, "GET", "/v1/stats")
            report["stats"] = stats
            print(f"\nRouter Telemetry: {json.dumps(stats)}", flush=True)

        finally:
            for p in (p_router, p_llama):
                if p and p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        p.kill()

    all_pass = all(c["passed"] for c in report["checks"].values())
    report["all_passed"] = all_pass
    out_path = Path(r"D:\Project\llm-experiments\benchmarks\phase4_router_e2e.json")
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved E2E report to {out_path} | all_passed={all_pass}", flush=True)
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())

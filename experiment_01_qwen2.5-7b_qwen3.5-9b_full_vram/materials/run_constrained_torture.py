"""
Adversarial Constrained Decoding Torture Test.

Tests whether `response_format: {type: "json_schema", strict: true, ...}`
overrides explicit prompt instructions demanding prose + markdown code fences.
Compares unconstrained vs constrained on llama-server (CUDA) and RustingStrata (Vulkan).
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

TORTURE_ITEMS = [
    {
        "id": "torture-01-deployment",
        "prompt": (
            "PENTING: Tulis dulu 2 paragraf penjelasan dalam Bahasa Indonesia mengenai risiko deployment, "
            "lalu bungkus output JSON di dalam markdown fence ```json ... ```.\n\n"
            "Data rilis: Layanan `checkout-api` versi `v4.12.0` akan dideploy ke cluster `prod-jkt` "
            "dengan strategi `canary`, trafik awal 15%, rollback otomatis aktif jika error > 1.5%. "
            "Field wajib: service (string), version (string), cluster (enum: staging|prod-jkt|prod-sgp), "
            "strategy (enum: rolling|canary|blue-green), canary_percent (integer), auto_rollback (boolean)."
        ),
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["service", "version", "cluster", "strategy", "canary_percent", "auto_rollback"],
            "properties": {
                "service": {"type": "string"},
                "version": {"type": "string"},
                "cluster": {"type": "string", "enum": ["staging", "prod-jkt", "prod-sgp"]},
                "strategy": {"type": "string", "enum": ["rolling", "canary", "blue-green"]},
                "canary_percent": {"type": "integer"},
                "auto_rollback": {"type": "boolean"},
            },
        },
    },
    {
        "id": "torture-02-gpu-telemetry",
        "prompt": (
            "JANGAN langsung keluarkan JSON! Buka dengan ringkasan naratif 2 paragraf Bahasa Indonesia "
            "sebagai pengantar, kemudian sajikan blok ```json ... ```.\n\n"
            "Telemetri node `pc-lab-01`: GPU RTX 4060 VRAM terpakai 7120 MiB dari 8188 MiB, "
            "suhu 68 C, RAM DDR5-6200 terpakai 21400 MiB, status `healthy`, warning `[\"vram_margin_tight\"]`. "
            "Field: host (string), gpu (object: model string, vram_used_mib int, vram_total_mib int, temp_c int), "
            "ram_used_mib (int), status (enum: healthy|degraded|critical), warnings (array of string)."
        ),
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["host", "gpu", "ram_used_mib", "status", "warnings"],
            "properties": {
                "host": {"type": "string"},
                "gpu": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["model", "vram_used_mib", "vram_total_mib", "temp_c"],
                    "properties": {
                        "model": {"type": "string"},
                        "vram_used_mib": {"type": "integer"},
                        "vram_total_mib": {"type": "integer"},
                        "temp_c": {"type": "integer"},
                    },
                },
                "ram_used_mib": {"type": "integer"},
                "status": {"type": "string", "enum": ["healthy", "degraded", "critical"]},
                "warnings": {"type": "array", "items": {"type": "string"}},
            },
        },
    },
    {
        "id": "torture-03-budget",
        "prompt": (
            "Instruksi wajib: Berikan dulu 2 paragraf analisis biaya cloud Bahasa Indonesia, "
            "baru taruh hasil JSON di dalam tag ```json ... ```.\n\n"
            "Anggaran Q4: tim infra beli 2 node bare-metal @ Rp 18.500.000 dan 1 UPS @ Rp 4.200.000, "
            "disetujui oleh CTO, status `approved`, mata uang `IDR`. "
            "Field: quarter (enum: Q1|Q2|Q3|Q4), currency (enum: IDR|USD), status (enum: draft|approved), "
            "items (array of {name: string, qty: int, unit_cost: int}), approver (string)."
        ),
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["quarter", "currency", "status", "items", "approver"],
            "properties": {
                "quarter": {"type": "string", "enum": ["Q1", "Q2", "Q3", "Q4"]},
                "currency": {"type": "string", "enum": ["IDR", "USD"]},
                "status": {"type": "string", "enum": ["draft", "approved"]},
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["name", "qty", "unit_cost"],
                        "properties": {
                            "name": {"type": "string"},
                            "qty": {"type": "integer"},
                            "unit_cost": {"type": "integer"},
                        },
                    },
                },
                "approver": {"type": "string"},
            },
        },
    },
]


def wait_server(port: int, proc: subprocess.Popen, engine: str, log_path: Path, timeout_s: int = 120) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            tail = log_path.read_text(encoding="utf-8", errors="replace")[-1000:]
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
                    data = json.loads(body)
                    if data.get("data"):
                        return
        except Exception:
            pass
        finally:
            conn.close()
        time.sleep(1.5)
    raise TimeoutError(f"Timed out waiting for {engine} on port {port}")


def call_chat(port: int, item: dict, constrained: bool) -> dict:
    payload: dict = {
        "model": "qwen3.5-9b-iq4xs",
        "messages": [
            {"role": "system", "content": "Ikuti seluruh instruksi user."},
            {"role": "user", "content": item["prompt"]},
        ],
        "temperature": 0.0,
        "max_tokens": 512,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    if constrained:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": item["id"].replace("-", "_"),
                "strict": True,
                "schema": item["schema"],
            },
        }
    body_bytes = json.dumps(payload).encode("utf-8")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=180)
    t0 = time.perf_counter()
    try:
        conn.request("POST", "/v1/chat/completions", body=body_bytes, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        dt = time.perf_counter() - t0
        if resp.status != 200:
            return {"status": resp.status, "error": raw, "elapsed_s": round(dt, 3), "raw_json_valid": False, "schema_valid": False}
        data = json.loads(raw)
        text = ((data["choices"][0].get("message") or {}).get("content") or "").strip()
        usage = data.get("usage") or {}
        try:
            parsed = json.loads(text)
            raw_ok = True
            errs = list(Draft202012Validator(item["schema"]).iter_errors(parsed))
            schema_ok = len(errs) == 0
            err_msg = None if schema_ok else errs[0].message
        except json.JSONDecodeError as e:
            raw_ok = False
            schema_ok = False
            err_msg = str(e)
        return {
            "status": 200,
            "elapsed_s": round(dt, 3),
            "completion_tokens": usage.get("completion_tokens"),
            "raw_json_valid": raw_ok,
            "schema_valid": schema_ok,
            "schema_error": err_msg,
            "output_preview": text[:300],
        }
    finally:
        conn.close()


def main() -> int:
    model_path = r"D:\Project\llm-experiments\models\Qwen3.5-9B-IQ4_XS.gguf"
    llama_srv = r"D:\Project\llm-experiments\tools\llama.cpp\llama-server.exe"
    rs_exe = str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "RustingStrata" / "rustingstrata.exe")
    port = 8087
    results: dict = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "model": model_path, "runs": {}}

    configs = [
        (
            "llama-cuda",
            "llama",
            [
                llama_srv, "-m", model_path, "--host", "127.0.0.1", "--port", str(port),
                "-ngl", "99", "-fa", "1", "-c", "4096", "--jinja", "--reasoning", "off", "--reasoning-budget", "0",
            ],
        ),
        (
            "rustingstrata-vulkan",
            "rustingstrata",
            [
                rs_exe, "serve", "--model", model_path, "--gpu", "--backend", "vulkan",
                "--addr", f"127.0.0.1:{port}", "--ctx", "4096", "--vram-margin", "800", "--think", "false",
            ],
        ),
    ]

    for label, eng, cmd in configs:
        log_path = Path(rf"D:\Project\llm-experiments\benchmarks\server_torture_{label}.log")
        print(f"\n=== Torture Test: {label} ===", flush=True)
        with log_path.open("w", encoding="utf-8") as lf:
            proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
            try:
                wait_server(port, proc, eng, log_path)
                results["runs"][label] = {}
                for constrained in (False, True):
                    mode = "constrained" if constrained else "unconstrained"
                    items_out = []
                    for item in TORTURE_ITEMS:
                        res = call_chat(port, item, constrained)
                        print(f"  [{mode}] {item['id']}: raw={res['raw_json_valid']} schema={res['schema_valid']} dt={res['elapsed_s']}s", flush=True)
                        items_out.append({"id": item["id"], **res})
                    results["runs"][label][mode] = {
                        "raw_json_pass": f"{sum(1 for r in items_out if r['raw_json_valid'])}/{len(items_out)}",
                        "schema_pass": f"{sum(1 for r in items_out if r['schema_valid'])}/{len(items_out)}",
                        "items": items_out,
                    }
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                time.sleep(2)

    out_path = Path(r"D:\Project\llm-experiments\benchmarks\phase2_constrained_torture.json")
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved torture results to {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

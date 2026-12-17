"""
Local VLM (Vision-Language Model) Benchmark on RTX 4060 8 GB.

Runs Qwen3.5-9B-IQ4_XS.gguf + Qwen3.5-9B-mmproj-F16.gguf on llama-server (CUDA),
records live VRAM via nvidia-smi, tests 4 synthetic PNG images via OpenAI multimodal API,
grades OCR/visual understanding accuracy, and writes phase3_vlm_bench.json.
"""

from __future__ import annotations

import base64
import http.client
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

TESTS = [
    {
        "id": "vlm-01-invoice",
        "image": r"D:\Project\llm-experiments\vlm\images\01_invoice_id.png",
        "prompt": (
            "Baca gambar invoice ini lalu jawab persis dalam format JSON tanpa fence: "
            '{"invoice_no": string, "vendor": string, "grand_total_idr": integer}.'
        ),
        "checks": [["inv-2026-409"], ["nusantara cloud"], ["2886000", "2.886.000"]],
    },
    {
        "id": "vlm-02-grafana",
        "image": r"D:\Project\llm-experiments\vlm\images\02_grafana_dashboard.png",
        "prompt": (
            "Analisis screenshot Grafana ini dalam Bahasa Indonesia singkat: sebutkan nama worker "
            "pada banner ALERT, persentase Peak CPU Load, jam puncak spike-nya, dan angka HTTP 5xx Rate."
        ),
        "checks": [["worker-api-03"], ["94%"], ["14:20"], ["12.4%"]],
    },
    {
        "id": "vlm-03-arch",
        "image": r"D:\Project\llm-experiments\vlm\images\03_arch_diagram.png",
        "prompt": (
            "Jelaskan alur arsitektur diagram ini dalam 3 poin: komponen router utamanya, "
            "dua model pada Fast Path vs Heavy Path, serta komponen cache-nya."
        ),
        "checks": [["axum"], ["qwen3.5-9b"], ["qwen3.6-35b-a3b"], ["semantic cache", "ort"]],
    },
    {
        "id": "vlm-04-rust-err",
        "image": r"D:\Project\llm-experiments\vlm\images\04_code_error_screenshot.png",
        "prompt": (
            "Baca screenshot terminal Rust ini: sebutkan kode error-nya, file dan nomor baris yang error, "
            "nama variabel yang ter-move, dan saran perbaikan dari compiler!"
        ),
        "checks": [["e0382"], ["router.rs"], ["14"], ["payload"], ["clone"]],
    },
]


def wait_server(port: int, proc: subprocess.Popen, log_path: Path, timeout_s: int = 120) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            tail = log_path.read_text(encoding="utf-8", errors="replace")[-1200:]
            raise RuntimeError(f"llama-server exited code {proc.returncode}:\n{tail}")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("GET", "/v1/models")
            resp = conn.getresponse()
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status == 200 and json.loads(body).get("data"):
                return
        except Exception:
            pass
        finally:
            conn.close()
        time.sleep(1.5)
    raise TimeoutError("Timed out waiting for VLM llama-server")


def query_vram_mb() -> int | None:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            text=True,
            timeout=5,
        )
        return int(out.strip().splitlines()[0].strip())
    except Exception:
        return None


def stream_vision(port: int, image_path: Path, prompt: str) -> dict:
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    payload = json.dumps(
        {
            "model": "qwen3.5-9b-vlm",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                    ],
                }
            ],
            "temperature": 0.0,
            "max_tokens": 384,
            "stream": True,
            "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"enable_thinking": False},
        }
    ).encode("utf-8")

    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=180)
    t0 = time.perf_counter()
    first_t: float | None = None
    chunks: list[str] = []
    usage: dict = {}
    timings: dict = {}
    try:
        conn.request("POST", "/v1/chat/completions", body=payload, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status}: {resp.read().decode('utf-8', errors='replace')}")
        while True:
            raw_line = resp.readline()
            if not raw_line:
                break
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line.startswith("data:"):
                continue
            ds = line[5:].strip()
            if ds == "[DONE]":
                break
            try:
                evt = json.loads(ds)
            except json.JSONDecodeError:
                continue
            if evt.get("usage"):
                usage = evt["usage"]
            if evt.get("timings"):
                timings = evt["timings"]
            ch = evt.get("choices") or []
            if ch:
                c = (ch[0].get("delta") or {}).get("content")
                if c:
                    if first_t is None:
                        first_t = time.perf_counter()
                    chunks.append(c)
    finally:
        conn.close()

    t_end = time.perf_counter()
    text = "".join(chunks).strip()
    ttft = (first_t - t0) if first_t is not None else (t_end - t0)
    gen_s = max((t_end - first_t) if first_t is not None else (t_end - t0), 1e-6)
    comp_tok = int(usage.get("completion_tokens") or max(1, len(text) // 4))
    return {
        "ttft_s": round(ttft, 3),
        "total_s": round(t_end - t0, 3),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": comp_tok,
        "decode_tok_s": round(comp_tok / gen_s, 2),
        "timings": timings,
        "output": text,
    }


def main() -> int:
    llama_srv = r"D:\Project\llm-experiments\tools\llama.cpp\llama-server.exe"
    m_path = r"D:\Project\llm-experiments\models\Qwen3.5-9B-IQ4_XS.gguf"
    mm_path = r"D:\Project\llm-experiments\models\vlm\Qwen3.5-9B-mmproj-F16.gguf"
    port = 8090
    log_path = Path(r"D:\Project\llm-experiments\benchmarks\server_vlm_qwen35_9b.log")

    cmd = [
        llama_srv, "-m", m_path, "-mm", mm_path,
        "-ngl", "99", "-fa", "1", "-c", "4096", "--jinja",
        "--reasoning", "off", "--reasoning-budget", "0",
        "--host", "127.0.0.1", "--port", str(port),
    ]

    vram_before = query_vram_mb()
    print(f"VRAM before VLM server: {vram_before} MiB", flush=True)
    results_list = []
    vram_loaded = None

    with log_path.open("w", encoding="utf-8") as lf:
        proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
        try:
            wait_server(port, proc, log_path, timeout_s=120)
            vram_loaded = query_vram_mb()
            print(f"VLM Server ready! Live VRAM loaded: {vram_loaded} MiB", flush=True)

            for item in TESTS:
                res = stream_vision(port, Path(item["image"]), item["prompt"])
                low = res["output"].lower()
                missing = [grp[0] for grp in item["checks"] if not any(opt in low for opt in grp)]
                passed = len(missing) == 0
                print(
                    f"  [{item['id']}] pass={passed} | prompt_tok={res['prompt_tokens']} "
                    f"| ttft={res['ttft_s']}s | dec={res['decode_tok_s']} tok/s | missing={missing}",
                    flush=True,
                )
                results_list.append({"id": item["id"], "passed": passed, "missing": missing, **res})
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)

    out_obj = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model": m_path,
        "mmproj": mm_path,
        "vram_before_mb": vram_before,
        "vram_loaded_mb": vram_loaded,
        "score": f"{sum(1 for r in results_list if r['passed'])}/{len(results_list)}",
        "avg_ttft_s": round(sum(r["ttft_s"] for r in results_list) / len(results_list), 3),
        "avg_decode_tok_s": round(sum(r["decode_tok_s"] for r in results_list) / len(results_list), 2),
        "results": results_list,
    }
    out_path = Path(r"D:\Project\llm-experiments\benchmarks\phase3_vlm_bench.json")
    out_path.write_text(json.dumps(out_obj, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved VLM results to {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

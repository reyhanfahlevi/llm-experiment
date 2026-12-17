"""
Long-Context Needle-in-a-Haystack (NIAH) KV Cache Quality Benchmark.

Starts `rustingstrata serve` sequentially for each requested KV cache format,
sends a ~10K-11K token Indonesian + backend engineering document containing
3 distinct facts ("needles") at ~15%, ~50%, and ~85% depth, grades 4 exact
recall checks (3 single-needle + 1 JSON aggregation), measures TTFT/decode tok/s,
and parses VRAM/KV allocation logs.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SERVICES = [
    ("auth-gateway", "Jakarta-West", "PostgreSQL 16", "gRPC", 14.2, 0.04),
    ("payment-ledger", "Jakarta-East", "CockroachDB", "HTTP/2", 38.7, 0.11),
    ("notif-dispatcher", "Surabaya-Edge", "Kafka 3.7", "AMQP", 9.5, 0.02),
    ("invoice-renderer", "Bandung-Core", "MinIO S3", "REST", 62.1, 0.19),
    ("fraud-scorer", "Jakarta-West", "ClickHouse", "gRPC", 21.8, 0.05),
    ("session-store", "Jakarta-Central", "Valkey 8.0", "RESP3", 2.4, 0.01),
    ("search-indexer", "Singapore-DR", "OpenSearch", "HTTP/1.1", 49.0, 0.08),
    ("webhook-relay", "Batam-Relay", "NATS JetStream", "TLS", 11.3, 0.03),
]

TOPICS = [
    "Audit latensi p99 dan manajemen koneksi pool untuk menjaga SLA 99.95% selama jam sibuk.",
    "Evaluasi ulang kapasitas buffer antrean agar lonjakan trafik gajian akhir bulan tidak memicu backpressure.",
    "Prosedur failover lintas zona apabila healthcheck internal mendeteksi packet loss di atas ambang batas 1.5%.",
    "Penyelarasan format log terstruktur JSON serta korelasi trace_id antara proxy ingress dan worker background.",
    "Optimasi ukuran batch komit ke disk serta rotasi kunci TLS otomatis menggunakan cert-manager internal.",
    "Pemeriksaan memori RSS kontainer sebelum menjalankan rolling restart agar tidak terjadi pemutusan request aktif.",
]

NEEDLE_1 = "CATATAN KONFIGURASI PRODUKSI: QUOTA_LIMIT_JAKARTA_7749 = 18450 req/min berlaku untuk klaster API eksternal."
NEEDLE_2 = "LOG AUDIT DARURAT: INSIDEN-2026-K8S-091: OOMKill pada pod worker-billing-04 karena memory leak di Redis pool v7.2.4."
NEEDLE_3 = 'RINGKASAN VERIFIKASI SKEMA: MIGRATION_CHECKSUM_V14 = "9f84c2e1-b73a-4410" telah tervalidasi pada node primary.'


def build_haystack(num_blocks: int = 120) -> str:
    """Build a varied ~10K-11K token Indonesian engineering logbook with 3 needles."""
    idx_n1 = int(num_blocks * 0.15)
    idx_n2 = int(num_blocks * 0.50)
    idx_n3 = int(num_blocks * 0.85)

    sections: list[str] = [
        "=== ARSIP OPERASIONAL & RUNBOOK INFRASTRUKTUR BACKEND TAHUN 2026 ==="
    ]
    for i in range(num_blocks):
        svc, region, store, proto, p99_ms, err_pct = SERVICES[i % len(SERVICES)]
        topic = TOPICS[(i * 3 + i // len(SERVICES)) % len(TOPICS)]
        day = (i % 28) + 1
        month = ((i // 28) % 12) + 1
        rps = 420 + (i * 37) % 1900
        cpu_pct = 24 + (i * 13) % 58
        mem_mb = 512 + (i * 97) % 3072
        block = (
            f"[Bagian {i + 1:03d} | 2026-{month:02d}-{day:02d} | {svc} @ {region}] "
            f"Layanan {svc} berkomunikasi via {proto} menuju backend {store}. "
            f"Trafik tercatat {rps} req/s, CPU {cpu_pct}%, memori aktif {mem_mb} MiB, "
            f"latensi p99 {p99_ms + (i % 7) * 0.6:.1f} ms, error rate {err_pct + (i % 4) * 0.01:.2f}%. "
            f"Ringkasan tindakan SRE: {topic}"
        )
        sections.append(block)
        if i == idx_n1:
            sections.append(NEEDLE_1)
        elif i == idx_n2:
            sections.append(NEEDLE_2)
        elif i == idx_n3:
            sections.append(NEEDLE_3)

    return "\n\n".join(sections)


def build_probes(haystack: str) -> list[dict]:
    """Return the 4 deterministic recall prompts."""
    sys_msg = (
        "Anda adalah asisten SRE yang menjawab persis berdasarkan arsip dokumen yang diberikan. "
        "Jawab singkat, akurat, dan jangan mengarang nilai."
    )
    return [
        {
            "id": "needle-1-quota",
            "prompt": (
                f"{haystack}\n\nPertanyaan: Berapa angka nilai QUOTA_LIMIT_JAKARTA_7749 "
                "(dalam req/min) yang tercatat di dokumen? Jawab singkat."
            ),
            "expected": ["18450"],
        },
        {
            "id": "needle-2-incident",
            "prompt": (
                f"{haystack}\n\nPertanyaan: Pada INSIDEN-2026-K8S-091, sebutkan nama pod "
                "yang mengalami OOMKill beserta penyebab dan versi komponennya."
            ),
            "expected": ["worker-billing-04", "v7.2.4", "redis"],
        },
        {
            "id": "needle-3-checksum",
            "prompt": (
                f"{haystack}\n\nPertanyaan: Apa nilai persis string MIGRATION_CHECKSUM_V14 "
                "di dalam dokumen?"
            ),
            "expected": ["9f84c2e1-b73a-4410"],
        },
        {
            "id": "needle-4-json",
            "prompt": (
                f"{haystack}\n\nTugas: Ekstrak ketiga fakta kunci di atas menjadi SATU JSON valid "
                "tanpa markdown fence dan tanpa teks tambahan dengan kunci persis: "
                '{"quota": integer, "pod": string, "checksum": string}.'
            ),
            "expected": ["18450", "worker-billing-04", "9f84c2e1-b73a-4410"],
            "is_json": True,
        },
    ]


def wait_for_server(port: int, proc: subprocess.Popen, timeout_s: int = 180) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Server exited prematurely with code {proc.returncode}")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("GET", "/v1/models")
            resp = conn.getresponse()
            resp.read()
            if resp.status == 200:
                return
        except Exception:
            time.sleep(1.5)
        finally:
            conn.close()
    raise TimeoutError(f"Timed out waiting for server on port {port}")


def stream_chat(port: int, system_prompt: str, user_prompt: str, max_tokens: int = 256, model_name: str = "qwen4-35b-a3b") -> dict:
    payload = json.dumps(
        {
            "model": model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.0,
            "max_tokens": max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"enable_thinking": False},
        }
    ).encode("utf-8")

    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=300)
    t0 = time.perf_counter()
    first_tok_t: float | None = None
    chunks: list[str] = []
    usage: dict = {}

    try:
        conn.request(
            "POST",
            "/v1/chat/completions",
            body=payload,
            headers={"Content-Type": "application/json"},
        )
        resp = conn.getresponse()
        if resp.status != 200:
            body = resp.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {resp.status}: {body}")

        while True:
            raw_line = resp.readline()
            if not raw_line:
                break
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if data_str == "[DONE]":
                break
            try:
                evt = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            if evt.get("usage"):
                usage = evt["usage"]
            choices = evt.get("choices") or []
            if choices:
                content = (choices[0].get("delta") or {}).get("content")
                if content:
                    if first_tok_t is None:
                        first_tok_t = time.perf_counter()
                    chunks.append(content)
    finally:
        conn.close()

    t_end = time.perf_counter()
    text = "".join(chunks).strip()
    ttft = (first_tok_t - t0) if first_tok_t is not None else (t_end - t0)
    gen_elapsed = (t_end - first_tok_t) if first_tok_t is not None else 0.0
    comp_tokens = int(usage.get("completion_tokens") or max(1, len(text) // 4))
    decode_tps = (comp_tokens / gen_elapsed) if gen_elapsed > 0 and comp_tokens > 0 else 0.0

    return {
        "response": text,
        "ttft_s": round(ttft, 3),
        "total_s": round(t_end - t0, 3),
        "decode_tok_s": round(decode_tps, 2),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
    }


def grade_probe(probe: dict, response_text: str) -> dict:
    lower = response_text.lower()
    if probe.get("is_json"):
        cleaned = response_text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if len(lines) >= 3 and lines[-1].strip() == "```":
                cleaned = "\n".join(lines[1:-1]).strip()
        try:
            obj = json.loads(cleaned)
            ok = (
                obj.get("quota") == 18450
                and "worker-billing-04" in str(obj.get("pod", "")).lower()
                and obj.get("checksum") == "9f84c2e1-b73a-4410"
            )
            return {"passed": ok, "json_valid": True, "parsed": obj}
        except json.JSONDecodeError:
            return {"passed": False, "json_valid": False, "parsed": None}

    missing = [tok for tok in probe["expected"] if tok.lower() not in lower]
    return {"passed": len(missing) == 0, "missing": missing}


def parse_server_vram(log_text: str) -> dict:
    info: dict[str, str | int | float] = {}
    for line in log_text.splitlines():
        if "KV" in line and "MB" in line and "weights" in line:
            info["vram_plan_line"] = line.strip()
        m_kv = re.search(r"KV\s+(\d+)\s*MB", line)
        if m_kv:
            info["kv_mb"] = int(m_kv.group(1))
        m_res = re.search(r"(\d+)/(\d+)\s+experts\s+resident", line)
        if m_res:
            info["resident_experts"] = int(m_res.group(1))
            info["total_experts"] = int(m_res.group(2))
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description="Run NIAH KV cache quality check.")
    parser.add_argument(
        "--model-path",
        default=r"D:\Project\llm-experiments\models\Qwen4-35B-A3B-UD-IQ4_XS\UD-IQ4_XS\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf",
    )
    parser.add_argument("--model-name", default="qwen4-35b-a3b")
    parser.add_argument("--mtp-model", default="")
    parser.add_argument("--mtp", type=int, default=0)
    parser.add_argument("--backend", choices=["cuda", "vulkan"], default="cuda")
    parser.add_argument("--vram-margin", type=int, default=750)
    parser.add_argument("--anti-loop", action="store_true")
    parser.add_argument("--kv-formats", nargs="+", default=["f16", "q8", "q4"])
    parser.add_argument("--ctx", type=int, default=16384)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--blocks", type=int, default=120)
    parser.add_argument(
        "--out",
        default=r"D:\Project\llm-experiments\benchmarks\phase1_3_niah_kv.json",
    )
    args = parser.parse_args()

    exe = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "RustingStrata" / "rustingstrata.exe"
    if not exe.exists():
        raise FileNotFoundError(f"RustingStrata binary not found: {exe}")

    proc_env = os.environ.copy()
    if args.backend == "cuda":
        nvrtc_bin = Path(r"D:\Project\llm-experiments\tools\nvrtc\nvidia\cuda_nvrtc\bin")
        if nvrtc_bin.exists():
            proc_env["PATH"] = f"{nvrtc_bin};{proc_env.get('PATH', '')}"

    haystack = build_haystack(args.blocks)
    probes = build_probes(haystack)
    sys_prompt = (
        "Anda adalah asisten SRE yang menjawab persis berdasarkan arsip dokumen yang diberikan. "
        "Jawab singkat, akurat, dan jangan mengarang nilai."
    )

    all_results: dict = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model_path": args.model_path,
        "backend": args.backend,
        "mtp": args.mtp,
        "anti_loop": args.anti_loop,
        "ctx": args.ctx,
        "haystack_chars": len(haystack),
        "formats": {},
    }

    for kv in args.kv_formats:
        print(f"\n=== Testing NIAH with kv={kv} (ctx={args.ctx}, backend={args.backend}) ===", flush=True)
        log_path = Path(args.out).with_name(f"server_niah_{args.backend}_ctx{args.ctx}_kv{kv}.log")
        cmd = [
            str(exe),
            "serve",
            "--model",
            args.model_path,
            "--gpu",
            "--backend",
            args.backend,
            "--addr",
            f"127.0.0.1:{args.port}",
            "--ctx",
            str(args.ctx),
            "--vram-margin",
            str(args.vram_margin),
            "--think",
            "false",
            "--kv",
            kv,
            "--spec-type",
            "ngram-map-k",
        ]
        if args.mtp_model:
            cmd.extend(["--mtp-model", args.mtp_model])
        if args.mtp > 0:
            cmd.extend(["--mtp", str(args.mtp)])
        if args.anti_loop:
            cmd.extend(
                [
                    "--temp",
                    "0.3",
                    "--top-p",
                    "0.85",
                    "--top-k",
                    "20",
                    "--presence-penalty",
                    "1.0",
                    "--dry-multiplier",
                    "0.8",
                    "--force-sampling",
                ]
            )
        with log_path.open("w", encoding="utf-8") as log_f:
            proc = subprocess.Popen(cmd, stdout=log_f, stderr=subprocess.STDOUT, env=proc_env)
            try:
                wait_for_server(args.port, proc, timeout_s=180)
                probe_runs = []
                passed_count = 0
                for p in probes:
                    res = stream_chat(args.port, sys_prompt, p["prompt"], max_tokens=256, model_name=args.model_name)
                    grade = grade_probe(p, res["response"])
                    if grade["passed"]:
                        passed_count += 1
                    print(
                        f"  [{p['id']}] pass={grade['passed']} | prompt_tok={res['prompt_tokens']} "
                        f"| ttft={res['ttft_s']}s | dec={res['decode_tok_s']} tok/s | ans={res['response'][:90]!r}",
                        flush=True,
                    )
                    probe_runs.append({"id": p["id"], **res, "grade": grade})

                avg_ttft = round(sum(r["ttft_s"] for r in probe_runs) / len(probe_runs), 3)
                avg_dec = round(sum(r["decode_tok_s"] for r in probe_runs) / len(probe_runs), 2)
                all_results["formats"][kv] = {
                    "score": f"{passed_count}/{len(probes)}",
                    "passed": passed_count,
                    "total": len(probes),
                    "avg_ttft_s": avg_ttft,
                    "avg_decode_tok_s": avg_dec,
                    "probes": probe_runs,
                }
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                time.sleep(2)

        log_text = log_path.read_text(encoding="utf-8", errors="replace")
        all_results["formats"][kv]["vram"] = parse_server_vram(log_text)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(all_results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved NIAH results to {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

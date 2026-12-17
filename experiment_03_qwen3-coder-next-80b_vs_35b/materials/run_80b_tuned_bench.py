"""
Benchmark & tune Qwen3-Coder-Next-UD-IQ2_M (80B-A3B, 23.25 GiB) on RTX 4060 8 GB + 32 GB DDR5-6200.

Reuses the exact 3 prompts from Phase 2.3 / Opsi A for apples-to-apples comparison against
Qwen3.6-35B-A3B-UD-IQ4_XS (74.61 tok/s peak with suffix speculative decoding).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_speculative_bench import PROMPTS, stream_prompt, wait_server


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="vulkan", choices=["vulkan", "cuda"])
    parser.add_argument("--vram-margin", type=int, default=800)
    parser.add_argument("--with-mtp", action="store_true")
    parser.add_argument(
        "--out",
        default=r"D:\Project\llm-experiments\benchmarks\bench_80b_a3b_tuned.json",
    )
    args = parser.parse_args()

    rs_exe = str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "RustingStrata" / "rustingstrata.exe")
    m_80b = r"D:\Project\llm-experiments\models\Qwen3-Coder-Next-UD-IQ2_M.gguf"
    port = 8092

    common = [
        rs_exe, "serve", "--model", m_80b, "--gpu", "--backend", args.backend,
        "--addr", f"127.0.0.1:{port}", "--ctx", "8192",
        "--vram-margin", str(args.vram_margin), "--think", "false",
    ]

    configs: list[tuple[str, list[str]]] = [
        ("80b_base_q8", common + ["--kv", "q8", "--spec-type", "none"]),
        ("80b_base_q4_fastcpu", common + ["--kv", "q4", "--fast-cpu", "--spec-type", "none"]),
        (
            "80b_ngram_q4_fastcpu",
            common + ["--kv", "q4", "--fast-cpu", "--spec-type", "ngram-map-k", "--spec-draft-n-max", "12"],
        ),
        (
            "80b_suffix_q4_fastcpu",
            common + ["--kv", "q4", "--fast-cpu", "--spec-type", "suffix", "--spec-draft-n-max", "16"],
        ),
    ]
    if args.with_mtp:
        configs.append(
            ("80b_mtp_q4_fastcpu", common + ["--kv", "q4", "--fast-cpu", "--mtp"])
        )

    env = os.environ.copy()
    if args.backend == "cuda":
        env["STRATA_NVRTC"] = r"D:\Project\llm-experiments\tools\nvrtc\nvidia\cuda_nvrtc\bin\nvrtc64_120_0.dll"

    results: dict = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model": m_80b,
        "backend": args.backend,
        "vram_margin": args.vram_margin,
        "runs": {},
    }

    for label, cmd in configs:
        log_path = Path(rf"D:\Project\llm-experiments\benchmarks\server_80b_{label}.log")
        print(f"\n=== 80B-A3B Tuned Bench: {label} ===", flush=True)
        with log_path.open("w", encoding="utf-8") as lf:
            proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env)
            try:
                wait_server(port, proc, "rustingstrata", log_path, timeout_s=240)
                prompt_runs = []
                for pr in PROMPTS:
                    res = stream_prompt(port, label, pr["prompt"], max_tokens=512)
                    print(
                        f"  [{pr['id']}] ttft={res['ttft_s']}s | dec={res['decode_tok_s']} tok/s | tok={res['completion_tokens']}",
                        flush=True,
                    )
                    prompt_runs.append(
                        {
                            "id": pr["id"],
                            "ttft_s": res["ttft_s"],
                            "total_s": res["total_s"],
                            "completion_tokens": res["completion_tokens"],
                            "decode_tok_s": res["decode_tok_s"],
                            "output_preview": res["output"][:120],
                        }
                    )
                avg_ttft = round(sum(r["ttft_s"] for r in prompt_runs) / len(prompt_runs), 3)
                avg_dec = round(sum(r["decode_tok_s"] for r in prompt_runs) / len(prompt_runs), 2)
                peak_dec = max(r["decode_tok_s"] for r in prompt_runs)
                results["runs"][label] = {
                    "status": "ok",
                    "avg_ttft_s": avg_ttft,
                    "avg_decode_tok_s": avg_dec,
                    "peak_decode_tok_s": peak_dec,
                    "prompts": prompt_runs,
                }
            except Exception as exc:
                print(f"  FAILED: {exc}", flush=True)
                results["runs"][label] = {"status": "failed", "error": str(exc)}
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                time.sleep(2)

        if log_path.exists():
            txt = log_path.read_text(encoding="utf-8", errors="replace")
            m = re.findall(r"plan:[^\n]*", txt)
            if m:
                results["runs"][label]["vram_plan"] = m[-1].strip()

    out_path = Path(args.out)
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved 80B-A3B tuned results to {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""
Push Qwen3.6-35B-A3B-UD-IQ4_XS past 60 tok/s on RTX 4060 8 GB + DDR5-6200.

Tests calibrated RustingStrata Vulkan with:
  1. tuned_base (kv=q4, vram-margin=512, --fast-cpu, spec=none)
  2. tuned_ngram (same + --spec-type ngram-map-k --spec-draft-n-max 12)
  3. tuned_suffix (same + --spec-type suffix --spec-draft-n-max 16)
  4. tuned_hybrid_draft08b (same + --draft-model Qwen3.5-0.8B-Q4_K_M + --spec-type ngram-map-k)
"""

from __future__ import annotations

import http.client
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Reuse exact prompts from Phase 2.3 speculative benchmark for apples-to-apples comparison
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_speculative_bench import PROMPTS, stream_prompt, wait_server


def main() -> int:
    rs_exe = str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "RustingStrata" / "rustingstrata.exe")
    m_35b = r"D:\Project\llm-experiments\models\Qwen3.6-35B-A3B-UD-IQ4_XS.gguf"
    m_draft = r"D:\Project\llm-experiments\models\Qwen3.5-0.8B-Q4_K_M.gguf"
    port = 8091

    base_args = [
        rs_exe, "serve", "--model", m_35b, "--gpu", "--backend", "vulkan",
        "--addr", f"127.0.0.1:{port}", "--ctx", "8192", "--kv", "q4",
        "--vram-margin", "512", "--fast-cpu", "--think", "false",
    ]

    configs = [
        ("tuned_base_fastcpu_m512", base_args + ["--spec-type", "none"]),
        ("tuned_ngram_fastcpu_m512", base_args + ["--spec-type", "ngram-map-k", "--spec-draft-n-max", "12"]),
        ("tuned_suffix_fastcpu_m512", base_args + ["--spec-type", "suffix", "--spec-draft-n-max", "16"]),
        (
            "tuned_hybrid_draft08b_ngram",
            base_args + ["--draft-model", m_draft, "--spec-type", "ngram-map-k", "--spec-draft-n-max", "8"],
        ),
    ]

    results: dict = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "runs": {}}

    for label, cmd in configs:
        log_path = Path(rf"D:\Project\llm-experiments\benchmarks\server_push60_{label}.log")
        print(f"\n=== Push-60 Bench: {label} ===", flush=True)
        with log_path.open("w", encoding="utf-8") as lf:
            proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
            try:
                wait_server(port, proc, "rustingstrata", log_path, timeout_s=180)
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

    out_path = Path(r"D:\Project\llm-experiments\benchmarks\push60_qwen36_35b.json")
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Push-60 results to {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

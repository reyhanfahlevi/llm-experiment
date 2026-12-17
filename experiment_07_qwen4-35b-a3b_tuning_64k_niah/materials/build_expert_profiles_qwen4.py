"""
Build 5 domain-specialized RustingStrata expert routing profiles (.f32) for Qwen4-35B-A3B-UD-IQ4_XS:
  1. coding-backend  (Go, Rust, Python, SQL, API & System Design)
  2. coding-web      (TypeScript, JavaScript, React/Next.js, Node.js, CSS)
  3. sre-devops      (Linux, Docker, Kubernetes, Bash, Log/Incident, JSON/YAML)
  4. general-id      (Bahasa Indonesia daily chat, writing, summarization)
  5. reasoning-arch  (Algorithms, complex debugging, system architecture & math)

Reuses the exact 5 domain corpora from build_expert_profiles.py for direct comparison
with Qwen3.6-35B-A3B, and computes pairwise top-1870 (actual Qwen4 RTX 4060 VRAM budget)
and top-2560 (Qwen3.6 comparison) expert overlap across all profiles.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

from build_expert_profiles import CORPORA, load_profile_f32, top_k_indices

RS_EXE = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "RustingStrata" / "rustingstrata.exe"
ACTIVE_PROFILE = Path(os.environ.get("LOCALAPPDATA", "")) / "rusting_strata" / "profile-qwen4exp-40x256-912.f32"
MODEL_PATH = Path(
    r"D:\Project\llm-experiments\models\Qwen4-35B-A3B-UD-IQ4_XS\UD-IQ4_XS\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
)
MTP_MODEL_PATH = Path(
    r"D:\Project\llm-experiments\models\Qwen4-35B-A3B-UD-IQ4_XS\mtp-Qwen4-35B-A3B-Q4_K_M.gguf"
)
PROFILES_DIR = Path(r"D:\Project\llm-experiments\profiles\qwen4-35b-a3b")


def parse_metrics(stderr: str) -> dict:
    metrics: dict = {}
    m_speed = re.search(
        r"prompt\s+(\d+)\s+tok\s+([\d.]+)\s+tok/s\s*\|\s*gen\s+(\d+)\s+tok\s+([\d.]+)\s+tok/s",
        stderr,
    )
    if m_speed:
        metrics["prompt_tokens"] = int(m_speed.group(1))
        metrics["prompt_tok_s"] = float(m_speed.group(2))
        metrics["gen_tokens"] = int(m_speed.group(3))
        metrics["gen_tok_s"] = float(m_speed.group(4))
    m_hit = re.search(r"expert hit rate\s+([\d.]+)%\s+\((\d+)\s+misses\),\s+cache swaps\s+(\d+)", stderr)
    if m_hit:
        metrics["expert_hit_rate_pct"] = float(m_hit.group(1))
        metrics["expert_misses"] = int(m_hit.group(2))
        metrics["cache_swaps"] = int(m_hit.group(3))
    m_gpu = re.search(r"(\d+)\s+of\s+(\d+)\s+experts on the GPU in\s+(\d+)\s+MB", stderr)
    if m_gpu:
        metrics["vram_experts"] = int(m_gpu.group(1))
        metrics["total_experts"] = int(m_gpu.group(2))
        metrics["vram_experts_mb"] = int(m_gpu.group(3))
    return metrics


def compute_overlap(profiles: dict[str, list[float]], k: int) -> dict[str, dict[str, float]]:
    top_sets = {name: top_k_indices(vals, k) for name, vals in profiles.items()}
    matrix: dict[str, dict[str, float]] = {}
    for a in top_sets:
        matrix[a] = {}
        for b in top_sets:
            matrix[a][b] = round(len(top_sets[a] & top_sets[b]) / float(k) * 100.0, 1)
    return matrix


def main() -> int:
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    report: dict = {
        "model": str(MODEL_PATH),
        "mtp_model": str(MTP_MODEL_PATH),
        "active_profile_name": ACTIVE_PROFILE.name,
        "profiles": {},
        "overlap_top1742": {},
        "overlap_top2560": {},
    }

    loaded_profiles: dict[str, list[float]] = {}

    for name, prompt in CORPORA.items():
        corpus_path = PROFILES_DIR / f"corpus_{name}.txt"
        corpus_path.write_text(prompt, encoding="utf-8")

        if ACTIVE_PROFILE.exists():
            ACTIVE_PROFILE.unlink()

        cmd = [
            str(RS_EXE),
            "generate",
            "--model", str(MODEL_PATH),
            "--mtp-model", str(MTP_MODEL_PATH),
            "--prompt", "-",
            "-n", "384",
            "--gpu",
            "--backend", "vulkan",
            "--ctx", "8192",
            "--kv", "q8",
            "--vram-margin", "750",
            "--think", "false",
        ]
        print(f"\n=== Building Qwen4 profile: {name} ===", flush=True)
        t0 = time.perf_counter()
        proc = subprocess.run(
            cmd,
            input=prompt,
            text=True,
            encoding="utf-8",
            capture_output=True,
        )
        elapsed = round(time.perf_counter() - t0, 2)
        if proc.returncode != 0:
            print(f"  FAILED (rc={proc.returncode}): {proc.stderr[-500:]}", flush=True)
            report["profiles"][name] = {"status": "failed", "rc": proc.returncode, "elapsed_s": elapsed}
            continue

        if not ACTIVE_PROFILE.exists():
            print(f"  ERROR: {ACTIVE_PROFILE} was not created!", flush=True)
            report["profiles"][name] = {"status": "missing_profile", "elapsed_s": elapsed}
            continue

        dest = PROFILES_DIR / f"{name}.f32"
        shutil.copy2(ACTIVE_PROFILE, dest)
        vals = load_profile_f32(dest)
        loaded_profiles[name] = vals
        nonzero = sum(1 for v in vals if v > 0.0)
        metrics = parse_metrics(proc.stderr)
        gen_tps = metrics.get("gen_tok_s", "?")
        hit_pct = metrics.get("expert_hit_rate_pct", "?")
        print(
            f"  OK in {elapsed}s | {dest.name} ({dest.stat().st_size} B, nonzero={nonzero}/{len(vals)}) "
            f"| gen={gen_tps} tok/s | hit={hit_pct}%",
            flush=True,
        )
        report["profiles"][name] = {
            "status": "ok",
            "elapsed_s": elapsed,
            "file": str(dest),
            "bytes": dest.stat().st_size,
            "nonzero_experts": nonzero,
            "total_experts": len(vals),
            **metrics,
        }

    # Activate coding-backend.f32 as the default active profile for Qwen4
    if (PROFILES_DIR / "coding-backend.f32").exists():
        shutil.copy2(PROFILES_DIR / "coding-backend.f32", ACTIVE_PROFILE)

    if loaded_profiles:
        report["overlap_top1742"] = compute_overlap(loaded_profiles, 1742)
        report["overlap_top2560"] = compute_overlap(loaded_profiles, 2560)

        print("\n=== Top-1742 VRAM Expert Overlap (%) [Actual RTX 4060 MTP Budget] ===", flush=True)
        for a, row in report["overlap_top1742"].items():
            print(f"  {a:15s}: " + "  ".join(f"{b}={row[b]:5.1f}%" for b in row), flush=True)

        print("\n=== Top-2560 Expert Overlap (%) [Qwen3.6 Comparison] ===", flush=True)
        for a, row in report["overlap_top2560"].items():
            print(f"  {a:15s}: " + "  ".join(f"{b}={row[b]:5.1f}%" for b in row), flush=True)

    out_json = PROFILES_DIR / "profiles_report.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved report to {out_json}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

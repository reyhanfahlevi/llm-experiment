"""
Speculative Decoding Benchmark (Phase 2.3).

Compares:
  - 2.3A: Draft-model speculative decoding on llama-server (CUDA)
          Target 9B-IQ4_XS (+/- 0.8B draft n_max=6,10) and Target 35B-A3B (+/- 0.8B draft)
  - 2.3B: Zero-VRAM context-lookup speculative decoding on RustingStrata (Vulkan)
          Target 35B-A3B (--spec-type none vs suffix vs ngram-map-k)

Measures wall-clock decode tok/s, TTFT, output parity, and parses server draft acceptance stats.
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

CODE_SNIPPET = """
package main

import (
\t"context"
\t"encoding/json"
\t"log"
\t"net/http"
\t"sync"
\t"time"
)

type OrderRecord struct {
\tOrderID     string  `json:"order_id"`
\tCustomerID  string  `json:"customer_id"`
\tAmountIDR   float64 `json:"amount_idr"`
\tStatus      string  `json:"status"`
\tRegion      string  `json:"region"`
\tRetryCount  int     `json:"retry_count"`
\tCreatedAt   int64   `json:"created_at"`
}

type OrderStore struct {
\tmu      sync.RWMutex
\trecords map[string]OrderRecord
}

func NewOrderStore() *OrderStore {
\treturn &OrderStore{records: make(map[string]OrderRecord)}
}

func (s *OrderStore) UpsertOrder(rec OrderRecord) {
\ts.mu.Lock()
\tdefer s.mu.Unlock()
\ts.records[rec.OrderID] = rec
}

func (s *OrderStore) GetOrder(id string) (OrderRecord, bool) {
\ts.mu.RLock()
\tdefer s.mu.RUnlock()
\tr, ok := s.records[id]
\treturn r, ok
}

func (s *OrderStore) ListPendingByRegion(region string) []OrderRecord {
\ts.mu.RLock()
\tdefer s.mu.RUnlock()
\tvar out []OrderRecord
\tfor _, rec := range s.records {
\t\tif rec.Region == region && rec.Status == "PENDING" {
\t\t\tout = append(out, rec)
\t\t}
\t}
\treturn out
}

func HandleCreateOrder(store *OrderStore) http.HandlerFunc {
\treturn func(w http.ResponseWriter, r *http.Request) {
\t\tvar rec OrderRecord
\t\tif err := json.NewDecoder(r.Body).Decode(&rec); err != nil {
\t\t\thttp.Error(w, "invalid json", http.StatusBadRequest)
\t\t\treturn
\t\t}
\t\trec.CreatedAt = time.Now().Unix()
\t\tif rec.Status == "" {
\t\t\trec.Status = "PENDING"
\t\t}
\t\tstore.UpsertOrder(rec)
\t\tw.Header().Set("Content-Type", "application/json")
\t\tw.WriteHeader(http.StatusCreated)
\t\t_ = json.NewEncoder(w).Encode(rec)
\t}
}

func HandleGetOrder(store *OrderStore) http.HandlerFunc {
\treturn func(w http.ResponseWriter, r *http.Request) {
\t\tid := r.URL.Query().Get("id")
\t\trec, ok := store.GetOrder(id)
\t\tif !ok {
\t\t\thttp.Error(w, "not found", http.StatusNotFound)
\t\t\treturn
\t\t}
\t\tw.Header().Set("Content-Type", "application/json")
\t\t_ = json.NewEncoder(w).Encode(rec)
\t}
}

func WorkerSweep(ctx context.Context, store *OrderStore, region string) {
\tticker := time.NewTicker(5 * time.Second)
\tdefer ticker.Stop()
\tfor {
\t\tselect {
\t\tcase <-ctx.Done():
\t\t\treturn
\t\tcase <-ticker.C:
\t\t\titems := store.ListPendingByRegion(region)
\t\t\tlog.Printf("sweeping %d pending orders in %s", len(items), region)
\t\t}
\t}
}
"""

PROMPTS = [
    {
        "id": "spec-code-refactor",
        "prompt": (
            "Refactor kode Go berikut agar seluruh struct `OrderRecord`, `OrderStore`, method "
            "`UpsertOrder`, `GetOrder`, `ListPendingByRegion`, `HandleCreateOrder`, `HandleGetOrder`, "
            "dan `WorkerSweep` tetap mempertahankan nama simbol, field JSON, dan logika bisnis yang sama, "
            "tetapi tambahkan `UpdatedAt int64`, batas `MaxRetries int = 3`, serta error check kontekstual:\n\n"
            f"```go\n{CODE_SNIPPET.strip()}\n```"
        ),
    },
    {
        "id": "spec-json-extract",
        "prompt": (
            "Ubah tabel log transaksi berikut menjadi JSON array berisi object dengan field "
            "`order_id`, `customer`, `city`, `items_count` (int), `total_idr` (int), `status`:\n\n"
            "| ORD-8801 | Andi Wijaya | Jakarta | 3 item | Rp 450.000 | PAID |\n"
            "| ORD-8802 | Siti Aminah | Bandung | 1 item | Rp 185.000 | PENDING |\n"
            "| ORD-8803 | Budi Hartono | Surabaya | 5 item | Rp 1.250.000 | PAID |\n"
            "| ORD-8804 | Dewi Lestari | Medan | 2 item | Rp 320.000 | FAILED |\n"
            "| ORD-8805 | Raka Pratama | Yogyakarta | 4 item | Rp 890.000 | PAID |\n"
            "| ORD-8806 | Nina Kusuma | Semarang | 2 item | Rp 275.000 | REFUNDED |\n"
            "Keluarkan JSON valid saja tanpa penjelasan."
        ),
    },
    {
        "id": "spec-id-prose",
        "prompt": (
            "Tulis panduan teknis terstruktur dalam Bahasa Indonesia (~350 kata) mengenai "
            "cara kerja KV Cache Quantization dan Speculative Decoding pada GPU 8 GB VRAM, "
            "mencakup 3 bagian: Prinsip Kerja, Kapan Draft Model Efektif, dan Trade-off Latensi vs Memori."
        ),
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


def stream_prompt(port: int, model_label: str, user_prompt: str, max_tokens: int = 512) -> dict:
    payload = json.dumps(
        {
            "model": model_label,
            "messages": [
                {"role": "system", "content": "Jawab persis, ringkas, dan akurat sesuai instruksi."},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.0,
            "max_tokens": max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"enable_thinking": False},
        }
    ).encode("utf-8")

    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=240)
    t0 = time.perf_counter()
    first_t: float | None = None
    chunks: list[str] = []
    usage: dict = {}
    timings: dict = {}
    try:
        conn.request("POST", "/v1/chat/completions", body=payload, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        if resp.status != 200:
            raw = resp.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {resp.status}: {raw}")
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
    decode_tps = comp_tok / gen_s
    return {
        "ttft_s": round(ttft, 3),
        "total_s": round(t_end - t0, 3),
        "completion_tokens": comp_tok,
        "decode_tok_s": round(decode_tps, 2),
        "timings": timings,
        "output": text,
    }


def parse_draft_stats(log_text: str) -> dict:
    stats: dict = {}
    # llama-server logs draft acceptance ratios / draft tokens
    acc_matches = re.findall(r"draft[^\n]*accepted[^\n]*", log_text, flags=re.IGNORECASE)
    if acc_matches:
        stats["draft_log_lines"] = acc_matches[-6:]
    rs_drafts = re.findall(r"drafts[^\n]*|accepted[^\n]*", log_text, flags=re.IGNORECASE)
    if rs_drafts:
        stats["rs_spec_lines"] = rs_drafts[-6:]
    m_vram = re.findall(r"plan:[^\n]*", log_text)
    if m_vram:
        stats["vram_plan"] = m_vram[-1].strip()
    return stats


def main() -> int:
    llama_srv = r"D:\Project\llm-experiments\tools\llama.cpp\llama-server.exe"
    rs_exe = str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "RustingStrata" / "rustingstrata.exe")
    m_9b = r"D:\Project\llm-experiments\models\Qwen3.5-9B-IQ4_XS.gguf"
    m_35b = r"D:\Project\llm-experiments\models\Qwen3.6-35B-A3B-UD-IQ4_XS.gguf"
    m_draft = r"D:\Project\llm-experiments\models\Qwen3.5-0.8B-Q4_K_M.gguf"
    port = 8089

    configs = [
        # 2.3A Draft-model speculative on llama-server CUDA
        (
            "9b_llama_baseline",
            "llama",
            [
                llama_srv, "-m", m_9b, "--host", "127.0.0.1", "--port", str(port),
                "-ngl", "99", "-fa", "1", "-c", "4096", "--reasoning", "off", "--reasoning-budget", "0",
            ],
        ),
        (
            "9b_llama_draft08b_nmax6",
            "llama",
            [
                llama_srv, "-m", m_9b, "-md", m_draft, "-ngld", "99", "--spec-draft-n-max", "6",
                "--host", "127.0.0.1", "--port", str(port),
                "-ngl", "99", "-fa", "1", "-c", "4096", "--reasoning", "off", "--reasoning-budget", "0",
            ],
        ),
        (
            "9b_llama_draft08b_nmax10",
            "llama",
            [
                llama_srv, "-m", m_9b, "-md", m_draft, "-ngld", "99", "--spec-draft-n-max", "10",
                "--host", "127.0.0.1", "--port", str(port),
                "-ngl", "99", "-fa", "1", "-c", "4096", "--reasoning", "off", "--reasoning-budget", "0",
            ],
        ),
        (
            "35b_llama_baseline",
            "llama",
            [
                llama_srv, "-m", m_35b, "-ngl", "99", "-ot", "exps=CPU", "-t", "6", "-fa", "1", "-c", "4096",
                "--host", "127.0.0.1", "--port", str(port), "--reasoning", "off", "--reasoning-budget", "0",
            ],
        ),
        (
            "35b_llama_draft08b_nmax6",
            "llama",
            [
                llama_srv, "-m", m_35b, "-md", m_draft, "-ngld", "99", "--spec-draft-n-max", "6",
                "-ngl", "99", "-ot", "exps=CPU", "-t", "6", "-fa", "1", "-c", "4096",
                "--host", "127.0.0.1", "--port", str(port), "--reasoning", "off", "--reasoning-budget", "0",
            ],
        ),
        # 2.3B Zero-VRAM Context-lookup speculative on RustingStrata Vulkan
        (
            "35b_rs_spec_none",
            "rustingstrata",
            [
                rs_exe, "serve", "--model", m_35b, "--gpu", "--backend", "vulkan",
                "--addr", f"127.0.0.1:{port}", "--ctx", "8192", "--kv", "q8",
                "--vram-margin", "800", "--think", "false", "--spec-type", "none",
            ],
        ),
        (
            "35b_rs_spec_suffix",
            "rustingstrata",
            [
                rs_exe, "serve", "--model", m_35b, "--gpu", "--backend", "vulkan",
                "--addr", f"127.0.0.1:{port}", "--ctx", "8192", "--kv", "q8",
                "--vram-margin", "800", "--think", "false", "--spec-type", "suffix",
            ],
        ),
        (
            "35b_rs_spec_ngram_map_k",
            "rustingstrata",
            [
                rs_exe, "serve", "--model", m_35b, "--gpu", "--backend", "vulkan",
                "--addr", f"127.0.0.1:{port}", "--ctx", "8192", "--kv", "q8",
                "--vram-margin", "800", "--think", "false", "--spec-type", "ngram-map-k",
            ],
        ),
    ]

    results: dict = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "runs": {}}
    baselines: dict[str, dict[str, str]] = {}

    for label, eng, cmd in configs:
        log_path = Path(rf"D:\Project\llm-experiments\benchmarks\server_spec_{label}.log")
        print(f"\n=== Speculative Bench: {label} ===", flush=True)
        with log_path.open("w", encoding="utf-8") as lf:
            proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
            try:
                wait_server(port, proc, eng, log_path, timeout_s=180)
                prompt_runs = []
                for pr in PROMPTS:
                    res = stream_prompt(port, label, pr["prompt"], max_tokens=512)
                    prefix120 = res["output"][:120]
                    group = label.split("_", 2)[0] + "_" + label.split("_", 2)[1]
                    if label.endswith("_baseline") or label.endswith("_none"):
                        baselines.setdefault(group, {})[pr["id"]] = prefix120
                        parity = True
                    else:
                        parity = baselines.get(group, {}).get(pr["id"]) == prefix120
                    print(
                        f"  [{pr['id']}] ttft={res['ttft_s']}s | dec={res['decode_tok_s']} tok/s | "
                        f"tok={res['completion_tokens']} | parity120={parity}",
                        flush=True,
                    )
                    prompt_runs.append(
                        {
                            "id": pr["id"],
                            "ttft_s": res["ttft_s"],
                            "total_s": res["total_s"],
                            "completion_tokens": res["completion_tokens"],
                            "decode_tok_s": res["decode_tok_s"],
                            "timings": res["timings"],
                            "parity_prefix120": parity,
                            "output_preview": prefix120,
                        }
                    )
                avg_ttft = round(sum(r["ttft_s"] for r in prompt_runs) / len(prompt_runs), 3)
                avg_dec = round(sum(r["decode_tok_s"] for r in prompt_runs) / len(prompt_runs), 2)
                results["runs"][label] = {
                    "status": "ok",
                    "avg_ttft_s": avg_ttft,
                    "avg_decode_tok_s": avg_dec,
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
            results["runs"][label]["log_stats"] = parse_draft_stats(log_path.read_text(encoding="utf-8", errors="replace"))

    out_path = Path(r"D:\Project\llm-experiments\benchmarks\phase2_speculative.json")
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved speculative results to {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

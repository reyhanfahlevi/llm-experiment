# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "httpx>=0.27",
#   "jsonschema>=4.23",
# ]
# ///
"""
Mini Eval Runner for Local Open-Weight LLM Experiments.
Calls any OpenAI-compatible endpoint (RustingStrata or llama-server on http://127.0.0.1:8080/v1),
measures TTFT, total latency, decode tok/s, validates JSON extraction schemas automatically,
and writes structured results to benchmarks/.
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator


def load_eval_set(path: Path, categories: list[str] | None = None) -> list[dict]:
    items = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            if categories and item["category"] not in categories:
                continue
            items.append(item)
    return items


def strip_markdown_fences(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if len(lines) >= 2 and lines[0].startswith("```") and lines[-1].strip() == "```":
            return "\n".join(lines[1:-1]).strip()
    return stripped


def run_prompt(
    client: httpx.Client,
    base_url: str,
    model: str,
    item: dict,
    temperature: float,
    max_tokens: int,
    use_response_format: bool,
    disable_thinking: bool,
) -> dict:
    payload: dict = {
        "model": model,
        "messages": [
            {"role": "system", "content": item["system_prompt"]},
            {"role": "user", "content": item["prompt"]},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if disable_thinking:
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    if use_response_format and item.get("json_schema"):
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": item["id"].replace("-", "_"),
                "strict": True,
                "schema": item["json_schema"],
            },
        }

    t0 = time.perf_counter()
    first_token_t: float | None = None
    chunks: list[str] = []
    reasoning_chars = 0
    usage: dict = {}

    with client.stream("POST", f"{base_url.rstrip('/')}/chat/completions", json=payload) as resp:
        resp.raise_for_status()
        for raw_line in resp.iter_lines():
            if not raw_line or not raw_line.startswith("data:"):
                continue
            data_str = raw_line[len("data:") :].strip()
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
                delta = choices[0].get("delta") or {}
                r_content = delta.get("reasoning_content") or ""
                c_content = delta.get("content") or ""
                if r_content:
                    reasoning_chars += len(r_content)
                content = c_content or r_content
                if content:
                    if first_token_t is None:
                        first_token_t = time.perf_counter()
                    if c_content:
                        chunks.append(c_content)

    t_end = time.perf_counter()
    output_text = "".join(chunks).strip()
    ttft_s = (first_token_t - t0) if first_token_t is not None else (t_end - t0)
    total_s = t_end - t0
    gen_s = max(t_end - (first_token_t or t0), 1e-6)
    completion_tokens = usage.get("completion_tokens") or max(1, len(output_text) // 4)
    prompt_tokens = usage.get("prompt_tokens")
    tok_per_s = completion_tokens / gen_s if completion_tokens else 0.0

    json_valid: bool | None = None
    fenced_json_valid: bool | None = None
    schema_valid: bool | None = None
    schema_error: str | None = None
    if item.get("json_schema"):
        validator = Draft202012Validator(item["json_schema"])
        try:
            parsed = json.loads(output_text)
            json_valid = True
            fenced_json_valid = True
            errors = sorted(validator.iter_errors(parsed), key=lambda e: e.path)
            if errors:
                schema_valid = False
                schema_error = "; ".join(e.message for e in errors[:3])
            else:
                schema_valid = True
        except json.JSONDecodeError as e:
            json_valid = False
            schema_valid = False
            schema_error = str(e)
            unfenced = strip_markdown_fences(output_text)
            if unfenced != output_text:
                try:
                    json.loads(unfenced)
                    fenced_json_valid = True
                except json.JSONDecodeError:
                    fenced_json_valid = False
            else:
                fenced_json_valid = False

    return {
        "id": item["id"],
        "category": item["category"],
        "difficulty": item["difficulty"],
        "ttft_s": round(ttft_s, 3),
        "total_s": round(total_s, 3),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "reasoning_chars": reasoning_chars,
        "decode_tok_s": round(tok_per_s, 2),
        "json_valid": json_valid,
        "fenced_json_valid": fenced_json_valid,
        "schema_valid": schema_valid,
        "schema_error": schema_error,
        "expected_checks": item["expected_checks"],
        "output": output_text,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local LLM Mini Eval Set")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080/v1")
    parser.add_argument("--model", required=True, help="Model name/tag for API & output filename")
    parser.add_argument("--engine", default="unknown", help="Engine label (rustingstrata / llama.cpp)")
    parser.add_argument("--eval-file", default=str(Path(__file__).resolve().parent.parent / "eval" / "eval_set.jsonl"))
    parser.add_argument("--out-dir", default=str(Path(__file__).resolve().parent.parent / "benchmarks"))
    parser.add_argument("--categories", nargs="*", help="Filter categories: coding json_extraction bahasa_indonesia reasoning")
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--constrained", action="store_true", help="Send response_format json_schema for JSON tasks")
    parser.add_argument("--disable-thinking", action="store_true", help="Send chat_template_kwargs.enable_thinking=False")
    parser.add_argument("--timeout", type=float, default=180.0)
    args = parser.parse_args()

    items = load_eval_set(Path(args.eval_file), args.categories)
    if not items:
        print("No eval items matched.", file=sys.stderr)
        return 1

    print(f"Running {len(items)} eval items against {args.base_url} (engine={args.engine}, model={args.model})")
    results = []
    with httpx.Client(timeout=args.timeout, trust_env=False) as client:
        for idx, item in enumerate(items, 1):
            print(f"[{idx}/{len(items)}] {item['id']} ({item['category']})...", end=" ", flush=True)
            try:
                res = run_prompt(
                    client,
                    args.base_url,
                    args.model,
                    item,
                    args.temperature,
                    args.max_tokens,
                    args.constrained,
                    args.disable_thinking,
                )
                extra = ""
                if res["json_valid"] is not None:
                    extra = f" | json={res['json_valid']} fenced={res['fenced_json_valid']} schema={res['schema_valid']}"
                print(f"TTFT={res['ttft_s']}s | {res['decode_tok_s']} tok/s{extra}")
                results.append(res)
            except Exception as exc:
                print(f"ERROR: {exc}")
                results.append({"id": item["id"], "category": item["category"], "error": str(exc)})

    ok = [r for r in results if "error" not in r]
    json_tasks = [r for r in ok if r.get("json_valid") is not None]
    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "engine": args.engine,
        "model": args.model,
        "base_url": args.base_url,
        "constrained": args.constrained,
        "disable_thinking": args.disable_thinking,
        "total_items": len(items),
        "completed": len(ok),
        "avg_ttft_s": round(sum(r["ttft_s"] for r in ok) / len(ok), 3) if ok else None,
        "avg_decode_tok_s": round(sum(r["decode_tok_s"] for r in ok) / len(ok), 2) if ok else None,
        "json_valid_rate": (
            f"{sum(1 for r in json_tasks if r['json_valid'])}/{len(json_tasks)}" if json_tasks else None
        ),
        "fenced_json_valid_rate": (
            f"{sum(1 for r in json_tasks if r['fenced_json_valid'])}/{len(json_tasks)}" if json_tasks else None
        ),
        "json_schema_rate": (
            f"{sum(1 for r in json_tasks if r['schema_valid'])}/{len(json_tasks)}" if json_tasks else None
        ),
    }

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_model = "".join(c if c.isalnum() or c in "._-" else "_" for c in args.model)
    out_file = out_dir / f"eval_{args.engine}_{safe_model}_{ts}.json"
    out_file.write_text(json.dumps({"summary": summary, "results": results}, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n=== SUMMARY ===")
    print(json.dumps(summary, indent=2))
    print(f"Saved to: {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

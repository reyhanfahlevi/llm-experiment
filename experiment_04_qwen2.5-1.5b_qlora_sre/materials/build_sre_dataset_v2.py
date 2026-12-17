"""
Build v2 SRE Incident Taxonomy training dataset with:
  1. Expanded prompt phrasing diversity (still strictly disjoint from sre_test.jsonl symptoms)
  2. General-knowledge Bahasa Indonesia + coding replay examples (~25%) to eliminate
     catastrophic forgetting on non-SRE prompts (e.g. explaining concepts in Indonesian).

Keeps existing D:/Project/llm-experiments/finetune/sre_test.jsonl UNCHANGED for fair v1 vs v2 comparison.
Outputs: D:/Project/llm-experiments/finetune/sre_train_v2.jsonl
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from build_sre_dataset import SYSTEM_PROMPT, TAXONOMY

TRAIN_TEMPLATES_V2 = [
    "[{time}] Alert {sev_hint}: Layanan `{svc}` melaporkan {sym}. Mohon klasifikasikan.",
    "Laporan on-call ({time}): Pada service `{svc}` terjadi gangguan: {sym}.",
    "Slack #ops-alert {time} | `{svc}` -> {sym}. Tolong routing tim dan runbook.",
    "Tiket masuk pukul {time}: Komponen `{svc}` mengalami kondisi {sym}.",
    "Monitoring {sev_hint} ({time}) - Terdeteksi anomali pada `{svc}`: {sym}. Tentukan JSON internal.",
    "Notifikasi operasional jam {time} untuk `{svc}`: {sym}. Klasifikasikan insiden ini.",
    "Insiden baru ({time}) [{sev_hint}] | service `{svc}`: {sym}. Routing sesuai taksonomi.",
]

# General Indonesian & coding replay examples (strictly NO overlap with retention test prompts:
# `is_palindrome` and `KV Cache` are NOT included here).
REPLAY_EXAMPLES = [
    (
        "Jawab ringkas dalam Bahasa Indonesia.",
        "Jelaskan dalam 2 kalimat Bahasa Indonesia apa fungsi Load Balancer pada arsitektur backend.",
        "Load Balancer mendistribusikan trafik masuk secara merata ke beberapa server backend agar tidak ada satu node pun yang kelebihan beban. Selain meningkatkan throughput, komponen ini juga melakukan health check otomatis untuk mengalihkan trafik dari server yang mengalami gangguan.",
    ),
    (
        "Jawab ringkas dalam Bahasa Indonesia.",
        "Jelaskan dalam 2 kalimat Bahasa Indonesia perbedaan utama antara TCP dan UDP.",
        "TCP adalah protokol berorientasi koneksi yang menjamin pengiriman data secara berurutan dan andal melalui mekanisme handshake serta retransmisi. Sebaliknya, UDP bersifat connectionless tanpa jaminan urutan paket sehingga memiliki latensi lebih rendah untuk streaming atau DNS.",
    ),
    (
        "Jawab ringkas dalam Bahasa Indonesia.",
        "Jelaskan dalam 2 kalimat Bahasa Indonesia apa itu indeks B-Tree di PostgreSQL.",
        "Indeks B-Tree adalah struktur data pohon seimbang yang mempercepat pencarian kesetaraan dan rentang nilai pada kolom tabel tanpa harus memindai seluruh baris. Dengan menjaga kedalaman pohon tetap rendah, PostgreSQL dapat menemukan lokasi baris di disk hanya dalam beberapa operasi I/O.",
    ),
    (
        "Jawab ringkas dalam Bahasa Indonesia.",
        "Jelaskan dalam 2 kalimat Bahasa Indonesia manfaat containerisasi menggunakan Docker.",
        "Docker mengemas aplikasi beserta seluruh dependensinya ke dalam image yang terisolasi sehingga perilakunya konsisten dari laptop pengembang hingga server produksi. Pendekatan ini juga jauh lebih ringan dibanding mesin virtual karena berbagi kernel sistem operasi host.",
    ),
    (
        "Jawab ringkas dalam Bahasa Indonesia.",
        "Jelaskan dalam 2 kalimat Bahasa Indonesia apa fungsi Reverse Proxy seperti Nginx.",
        "Reverse Proxy bertindak sebagai perantara di depan server aplikasi untuk menangani terminasi TLS, kompresi respons, serta caching konten statis. Lapisan ini juga menyembunyikan topologi jaringan internal dan membantu membatasi laju permintaan (rate limiting) dari klien.",
    ),
    (
        "Jawab ringkas dalam Bahasa Indonesia.",
        "Jelaskan dalam 2 kalimat Bahasa Indonesia apa penyebab utama deadlock pada basis data.",
        "Deadlock terjadi ketika dua atau lebih transaksi saling mengunci resource yang dibutuhkan satu sama lain secara siklis sehingga tidak ada yang bisa melanjutkan eksekusi. Basis data biasanya memutus kebuntuan ini dengan membatalkan salah satu transaksi secara otomatis dan mengembalikan error.",
    ),
    (
        "Jawab ringkas dalam Bahasa Indonesia.",
        "Jelaskan dalam 2 kalimat Bahasa Indonesia apa tujuan dari Circuit Breaker pada microservice.",
        "Pola Circuit Breaker memutus sementara panggilan ke layanan hilir yang sedang gagal agar kesalahan tidak merembet ke seluruh sistem. Setelah jeda waktu tertentu, sirkuit akan menguji ulang kesehatan layanan secara bertahap sebelum membuka trafik penuh kembali.",
    ),
    (
        "Jawab ringkas dalam Bahasa Indonesia.",
        "Jelaskan dalam 2 kalimat Bahasa Indonesia peran Message Queue seperti Kafka atau RabbitMQ.",
        "Message Queue memisahkan pengirim dan penerima pesan secara asinkron agar lonjakan trafik dapat ditampung dalam antrean tanpa menjatuhkan worker backend. Mekanisme ini meningkatkan ketahanan sistem karena pesan tetap tersimpan dan dapat diproses ulang apabila konsumen sempat terputus.",
    ),
    (
        "Jawab ringkas dalam Bahasa Indonesia.",
        "Jelaskan dalam 2 kalimat Bahasa Indonesia apa arti idempotency pada API pembayaran.",
        "Idempotency berarti permintaan yang sama dapat dikirim berulang kali tanpa menghasilkan efek samping ganda seperti pemotongan saldo dua kali. Biasanya klien menyertakan idempotency key unik sehingga server dapat mengembalikan hasil transaksi sebelumnya saat terjadi retry jaringan.",
    ),
    (
        "Jawab ringkas dalam Bahasa Indonesia.",
        "Jelaskan dalam 2 kalimat Bahasa Indonesia apa itu Garbage Collection pada runtime bahasa pemrograman.",
        "Garbage Collection adalah mekanisme otomatis yang mengidentifikasi dan membebaskan blok memori yang tidak lagi direferensikan oleh program. Hal ini mengurangi risiko kebocoran memori dan dangling pointer, meskipun terkadang dapat menimbulkan jeda latensi singkat.",
    ),
    (
        "You are a concise coding assistant.",
        "Tulis fungsi Python singkat `clamp(val: float, lo: float, hi: float) -> float` tanpa penjelasan panjang.",
        "```python\ndef clamp(val: float, lo: float, hi: float) -> float:\n    return max(lo, min(val, hi))\n```",
    ),
    (
        "You are a concise coding assistant.",
        "Tulis fungsi Python singkat `chunk_list(items: list, size: int) -> list[list]` tanpa penjelasan panjang.",
        "```python\ndef chunk_list(items: list, size: int) -> list[list]:\n    return [items[i : i + size] for i in range(0, len(items), size)]\n```",
    ),
    (
        "You are a concise coding assistant.",
        "Tulis fungsi Python singkat `flatten_once(nested: list[list]) -> list` tanpa penjelasan panjang.",
        "```python\ndef flatten_once(nested: list[list]) -> list:\n    return [x for sub in nested for x in sub]\n```",
    ),
    (
        "You are a concise coding assistant.",
        "Tulis fungsi Python singkat `count_words(text: str) -> dict[str, int]` tanpa penjelasan panjang.",
        "```python\nfrom collections import Counter\n\ndef count_words(text: str) -> dict[str, int]:\n    return dict(Counter(text.lower().split()))\n```",
    ),
]


def main() -> None:
    rng = random.Random(20261217)
    out_dir = Path(r"D:\Project\llm-experiments\finetune")
    train_items = []

    # 40 SRE examples per category = 200 SRE examples
    for cat in TAXONOMY:
        for i in range(40):
            svc = rng.choice(cat["services"])
            sym_tpl = rng.choice(cat["symptoms_train"])
            sym = sym_tpl.format(
                ver=f"v{rng.randint(2,5)}.{rng.randint(0,19)}.{rng.randint(0,9)}",
                pct=rng.randint(86, 99),
                ms=rng.randint(450, 2900),
                sec=rng.randint(15, 180),
                cnt=rng.randint(6, 28),
            )
            time_str = f"{rng.randint(0,23):02d}:{rng.randint(0,59):02d} WIB"
            sev_hint = rng.choice(["ALERT", "NOTICE", "EVENT", "WARNING", "INFO"])
            tpl = rng.choice(TRAIN_TEMPLATES_V2)
            user_prompt = tpl.format(time=time_str, sev_hint=sev_hint, svc=svc, sym=sym)
            target_obj = {
                "route_team": cat["route_team"],
                "severity": cat["severity"],
                "sla_minutes": cat["sla_minutes"],
                "runbook_id": cat["runbook_id"],
                "pager_duty": cat["pager_duty"],
                "summary_id": cat["summary"],
            }
            train_items.append(
                {
                    "id": f"train-v2-{cat['key']}-{i + 1:03d}",
                    "category": cat["key"],
                    "system": SYSTEM_PROMPT,
                    "user": user_prompt,
                    "assistant": json.dumps(target_obj, ensure_ascii=False),
                    "target": target_obj,
                }
            )

    # Add general replay examples (4x repeated = 56 examples, ~22% of total)
    replay_idx = 0
    for _ in range(4):
        for sys_p, usr_p, asst_p in REPLAY_EXAMPLES:
            replay_idx += 1
            train_items.append(
                {
                    "id": f"replay-{replay_idx:03d}",
                    "category": "general_replay",
                    "system": sys_p,
                    "user": usr_p,
                    "assistant": asst_p,
                }
            )

    rng.shuffle(train_items)
    out_path = out_dir / "sre_train_v2.jsonl"
    out_path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in train_items) + "\n", encoding="utf-8")
    print(f"Generated {len(train_items)} v2 train examples (200 SRE + {replay_idx} replay) -> {out_path}")


if __name__ == "__main__":
    main()

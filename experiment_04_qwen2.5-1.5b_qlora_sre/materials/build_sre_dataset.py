"""
Build deterministic Indonesian SRE Incident Taxonomy dataset for QLoRA fine-tuning.

Generates:
  - D:/Project/llm-experiments/finetune/sre_train.jsonl (160 examples)
  - D:/Project/llm-experiments/finetune/sre_test.jsonl  (20 strictly held-out unseen examples)

The internal taxonomy (route_team, severity, sla_minutes, runbook_id, pager_duty)
is NOT specified in the system prompt, so the base model cannot guess it without QLoRA.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

SYSTEM_PROMPT = (
    "Anda adalah classifier insiden SRE internal. "
    "Kembalikan hanya JSON valid sesuai format internal perusahaan."
)

TAXONOMY = [
    {
        "key": "redis",
        "route_team": "TEAM-INFRA",
        "severity": "P1",
        "sla_minutes": 15,
        "runbook_id": "RB-REDIS-01",
        "pager_duty": True,
        "summary": "Kebocoran koneksi atau cache Redis mengancam layanan.",
        "services": [
            "payment-webhook", "session-store", "rate-limiter", "cart-cache",
            "otp-broker", "token-blacklist", "feed-cache", "checkout-lock",
        ],
        "symptoms_train": [
            "connection pool Redis kehabisan slot setelah deploy {ver}",
            "memori Redis master melonjak hingga {pct}% karena key tanpa TTL menumpuk",
            "pubsub subscriber lupa close socket memicu timeout 504 ke gateway",
            "latency GET/SET Valkey cluster naik ke {ms} ms akibat evictions tinggi",
            "replica Redis terputus dan mengalami full resync berulang kali",
            "exhausted maxclients pada node Redis cache utama saat jam sibuk",
        ],
        "symptoms_test": [
            "pool koneksi Redis bocor pasca rilis {ver} bikin antrean membludak",
            "cache shard Redis-03 penuh {pct}% dan menolak penulisan session baru",
            "lonjakan koneksi IDLE ke klaster Redis memblokir worker autentikasi",
            "timeout pubsub Redis cluster tembus {ms} ms saat trafik promo",
        ],
    },
    {
        "key": "postgres",
        "route_team": "TEAM-DATA",
        "severity": "P2",
        "sla_minutes": 60,
        "runbook_id": "RB-PG-02",
        "pager_duty": False,
        "summary": "Degradasi query, lock, atau replikasi PostgreSQL.",
        "services": [
            "ledger-db", "orders-pg", "analytics-dw", "invoice-store",
            "user-profile-db", "inventory-pg", "audit-trail", "billing-db",
        ],
        "symptoms_train": [
            "query laporan bulanan melakukan sequential scan penuh dan lambat {ms} ms",
            "terdeteksi deadlock berulang di tabel transaksi saat job rekonsiliasi",
            "replication lag ke read-replica Surabaya tertinggal {sec} detik",
            "autovacuum tertinggal jauh sehingga dead tuples menumpuk di tabel utama",
            "lock contention pada ALTER TABLE blocking query baca tulis ringan",
            "indeks B-tree mengalami bloat tinggi membuat CPU DB bertahan {pct}%",
        ],
        "symptoms_test": [
            "replika baca Postgres tertunda {sec} detik dari primary node Jakarta",
            "slow query agregasi memicu antrean lock di tabel orders-pg selama {ms} ms",
            "beban CPU PostgreSQL stagnan di {pct}% karena kurang index pada kolom user_id",
            "transaksi batch saling menunggu row lock hingga memicu deadlock Postgres",
        ],
    },
    {
        "key": "k8s",
        "route_team": "TEAM-INFRA",
        "severity": "P1",
        "sla_minutes": 15,
        "runbook_id": "RB-K8S-03",
        "pager_duty": True,
        "summary": "Gangguan pod OOMKill, crash loop, atau disk node Kubernetes.",
        "services": [
            "worker-billing-04", "ingress-nginx", "pdf-exporter", "search-consumer",
            "notification-pod", "webhook-dispatcher", "media-transcoder", "cron-settler",
        ],
        "symptoms_train": [
            "pod mengalami OOMKill kode 137 karena RSS melewati batas memori container",
            "status pod terjebak CrashLoopBackOff sebanyak {cnt} restart dalam 10 menit",
            "disk ephemeral pada node Kubernetes mencapai {pct}% dan memicu pod eviction",
            "readiness probe gagal berturut-turut sehingga seluruh pod dilepas dari service",
            "node worker berstatus NotReady akibat kubelet kehabisan inode disk",
            "liveness probe timeout membuat deployment rollback gagal di cluster prod",
        ],
        "symptoms_test": [
            "kontainer pod di cluster prod terbunuh OOMKilled setelah memori menyentuh {pct}%",
            "node Kubernetes kehabisan ruang disk menyebabkan puluhan pod berstatus Evicted",
            "deployment terbaru masuk CrashLoopBackOff dengan {cnt} kali restart gagal",
            "pod worker mati mendadak karena exit code 137 di node worker-09",
        ],
    },
    {
        "key": "payment",
        "route_team": "TEAM-PAY",
        "severity": "P1",
        "sla_minutes": 15,
        "runbook_id": "RB-BILLING-04",
        "pager_duty": True,
        "summary": "Kegagalan transaksi QRIS, settlement, atau tagihan ganda.",
        "services": [
            "qris-acquirer", "midtrans-adapter", "va-settlement", "refund-engine",
            "card-tokenizer", "checkout-pay", "ewallet-bridge", "disbursement-svc",
        ],
        "symptoms_train": [
            "callback pembayaran QRIS gagal terverifikasi sehingga saldo terpotong dobel",
            "proses settlement harian ke bank partner ditolak dengan kode error gateway",
            "kartu kredit pengguna tertagih dua kali akibat retry idempotency key gagal",
            "webhook virtual account timeout dan tidak tercatat di sistem settlement",
            "antrean refund gagal diproses membuat dana pelanggan tertahan",
            "pembayaran e-wallet sukses di sisi provider tetapi status order masih unpaid",
        ],
        "symptoms_test": [
            "keluhan masuk tagihan kartu kredit ganda saat bayar lewat QRIS checkout",
            "rekonsiliasi settlement pembayaran ke bank partner gagal total malam ini",
            "status pembayaran QRIS sukses di aplikasi bank tapi gagal verifikasi di backend",
            "batch pencairan dana disbursement error sehingga mutasi tertahan semua",
        ],
    },
    {
        "key": "frontend_api",
        "route_team": "TEAM-APP",
        "severity": "P3",
        "sla_minutes": 240,
        "runbook_id": "RB-API-05",
        "pager_duty": False,
        "summary": "Bug ringan UI, typo, atau error validasi API non-kritis.",
        "services": [
            "web-portal", "admin-dashboard", "profile-api", "settings-ui",
            "marketing-cms", "catalog-search", "help-center", "partner-portal",
        ],
        "symptoms_train": [
            "ditemukan typo penulisan label tombol di halaman pengaturan profil",
            "dashboard analitik internal lambat memuat grafik di browser Safari",
            "endpoint validasi form mengembalikan HTTP 400 dengan pesan kurang jelas",
            "warna ikon dark mode di navbar sedikit terpotong pada layar mobile",
            "filter urutan tanggal di halaman riwayat non-kritis tidak tersimpan saat refresh",
            "halaman bantuan menampilkan margin footer bergeser beberapa piksel",
        ],
        "symptoms_test": [
            "tombol simpan di halaman pengaturan mengalami salah ketik label UI",
            "API preferensi tema mengembalikan HTTP 400 saat field opsional kosong",
            "tampilan kartu ringkasan pada admin dashboard agak lambat render di Firefox",
            "alignment teks di komponen tooltip portal web sedikit berantakan",
        ],
    },
]

TRAIN_TEMPLATES = [
    "[{time}] Alert {sev_hint}: Layanan `{svc}` melaporkan {sym}. Mohon klasifikasikan.",
    "Laporan on-call ({time}): Pada service `{svc}` terjadi gangguan: {sym}.",
    "Slack #ops-alert {time} | `{svc}` -> {sym}. Tolong routing tim dan runbook.",
    "Tiket masuk pukul {time}: Komponen `{svc}` mengalami kondisi {sym}.",
]

TEST_TEMPLATES = [
    "ESKALASI ({time}) - Sistem mendeteksi masalah di `{svc}` yaitu {sym}. Tentukan target tim dan runbook!",
    "Log monitoring jam {time} pada layanan `{svc}` mencatat: {sym}. Klasifikasikan ke JSON internal.",
]


def make_example(rng: random.Random, cat: dict, is_test: bool, idx: int) -> dict:
    svc = rng.choice(cat["services"])
    sym_tpl = rng.choice(cat["symptoms_test"] if is_test else cat["symptoms_train"])
    sym = sym_tpl.format(
        ver=f"v{rng.randint(2,5)}.{rng.randint(0,19)}.{rng.randint(0,9)}",
        pct=rng.randint(86, 99),
        ms=rng.randint(450, 2900),
        sec=rng.randint(15, 180),
        cnt=rng.randint(6, 28),
    )
    time_str = f"{rng.randint(0,23):02d}:{rng.randint(0,59):02d} WIB"
    sev_hint = "WARNING" if is_test else rng.choice(["ALERT", "NOTICE", "EVENT"])
    tpl = rng.choice(TEST_TEMPLATES if is_test else TRAIN_TEMPLATES)
    user_prompt = tpl.format(time=time_str, sev_hint=sev_hint, svc=svc, sym=sym)

    target_obj = {
        "route_team": cat["route_team"],
        "severity": cat["severity"],
        "sla_minutes": cat["sla_minutes"],
        "runbook_id": cat["runbook_id"],
        "pager_duty": cat["pager_duty"],
        "summary_id": cat["summary"],
    }
    return {
        "id": f"{'test' if is_test else 'train'}-{cat['key']}-{idx:03d}",
        "category": cat["key"],
        "system": SYSTEM_PROMPT,
        "user": user_prompt,
        "assistant": json.dumps(target_obj, ensure_ascii=False),
        "target": target_obj,
    }


def main() -> None:
    rng = random.Random(20261202)
    out_dir = Path(r"D:\Project\llm-experiments\finetune")
    out_dir.mkdir(parents=True, exist_ok=True)

    train_items = []
    test_items = []
    # 32 train per category = 160 total; 4 test per category = 20 total
    for cat in TAXONOMY:
        for i in range(32):
            train_items.append(make_example(rng, cat, is_test=False, idx=i + 1))
        for i in range(4):
            test_items.append(make_example(rng, cat, is_test=True, idx=i + 1))

    rng.shuffle(train_items)
    rng.shuffle(test_items)

    train_path = out_dir / "sre_train.jsonl"
    test_path = out_dir / "sre_test.jsonl"
    train_path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in train_items) + "\n", encoding="utf-8")
    test_path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in test_items) + "\n", encoding="utf-8")
    print(f"Generated {len(train_items)} train -> {train_path}")
    print(f"Generated {len(test_items)} test  -> {test_path}")


if __name__ == "__main__":
    main()

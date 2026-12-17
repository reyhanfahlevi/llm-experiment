"""
Generate 4 crisp synthetic PNG test images for Local VLM benchmarking on RTX 4060 8GB:
  1. 01_invoice_id.png       (Indonesian invoice OCR & math)
  2. 02_grafana_dashboard.png (Dark-mode telemetry dashboard + red alert)
  3. 03_arch_diagram.png     (Architecture flowchart for local LLM router)
  4. 04_code_error_screenshot.png (Terminal screenshot of Rust borrow-checker error)
"""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def load_font(name: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        rf"C:\Windows\Fonts\{name}",
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\consola.ttf",
    ]
    for path in candidates:
        p = Path(path)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                continue
    return ImageFont.load_default()


def make_invoice(out_dir: Path) -> Path:
    img = Image.new("RGB", (960, 620), "#FFFFFF")
    d = ImageDraw.Draw(img)
    f_title = load_font("arialbd.ttf", 30)
    f_head = load_font("arialbd.ttf", 20)
    f_body = load_font("arial.ttf", 20)
    f_mono = load_font("consola.ttf", 20)

    d.rectangle([0, 0, 960, 90], fill="#1E293B")
    d.text((40, 26), "INVOICE RESMI  |  PT NUSANTARA CLOUD", fill="#FFFFFF", font=f_title)
    d.text((40, 115), "No. Invoice : INV-2026-409", fill="#0F172A", font=f_head)
    d.text((40, 148), "Tanggal     : 02 Desember 2026", fill="#334155", font=f_body)
    d.text((540, 115), "Kepada : PT Maju Digital", fill="#0F172A", font=f_head)
    d.text((540, 148), "Status : MENUNGGU PEMBAYARAN", fill="#B91C1C", font=f_head)

    # Table header
    d.rectangle([40, 205, 920, 250], fill="#E2E8F0")
    d.text((55, 216), "Deskripsi Layanan", fill="#0F172A", font=f_head)
    d.text((430, 216), "Qty", fill="#0F172A", font=f_head)
    d.text((520, 216), "Harga Satuan", fill="#0F172A", font=f_head)
    d.text((740, 216), "Subtotal", fill="#0F172A", font=f_head)

    rows = [
        ("GPU Hosting RTX Node", "2", "Rp 1.200.000", "Rp 2.400.000"),
        ("Backup Storage S3 2TB", "1", "Rp   400.000", "Rp   400.000"),
    ]
    y = 268
    for desc, qty, price, sub in rows:
        d.text((55, y), desc, fill="#1E293B", font=f_body)
        d.text((438, y), qty, fill="#1E293B", font=f_mono)
        d.text((520, y), price, fill="#1E293B", font=f_mono)
        d.text((740, y), sub, fill="#1E293B", font=f_mono)
        d.line([(40, y + 36), (920, y + 36)], fill="#CBD5E1", width=1)
        y += 52

    # Summary
    d.text((520, 400), "Subtotal      : Rp 2.800.000", fill="#334155", font=f_mono)
    d.text((520, 434), "Diskon Promo  : -Rp  200.000", fill="#15803D", font=f_mono)
    d.text((520, 468), "PPN 11%       : Rp   286.000", fill="#334155", font=f_mono)
    d.rectangle([505, 508, 920, 565], fill="#0F172A")
    d.text((520, 524), "GRAND TOTAL   : Rp 2.886.000", fill="#FACC15", font=f_head)

    path = out_dir / "01_invoice_id.png"
    img.save(path)
    return path


def make_grafana(out_dir: Path) -> Path:
    img = Image.new("RGB", (1024, 620), "#111217")
    d = ImageDraw.Draw(img)
    f_title = load_font("arialbd.ttf", 24)
    f_head = load_font("arialbd.ttf", 20)
    f_body = load_font("consola.ttf", 18)

    d.rectangle([0, 0, 1024, 64], fill="#181B1F")
    d.text((28, 18), "Grafana Prod-JKT  |  Cluster Telemetry (Last 1h)", fill="#E2E8F0", font=f_title)

    # Red alert banner
    d.rectangle([28, 82, 996, 134], fill="#450A0A", outline="#EF4444", width=2)
    d.text((48, 96), "ALERT: worker-api-03 High Latency  (Active since 14:20 WIB)", fill="#FCA5A5", font=f_head)

    # KPI cards
    cards = [
        ("Peak CPU Load", "94%", "#F97316", 28),
        ("RAM Memory", "7.6 / 8.0 GB", "#38BDF8", 358),
        ("HTTP 5xx Rate", "12.4%", "#EF4444", 688),
    ]
    for title, val, col, x in cards:
        d.rectangle([x, 154, x + 308, 280], fill="#181B1F", outline="#2E323B", width=2)
        d.text((x + 20, 170), title, fill="#94A3B8", font=f_body)
        d.text((x + 20, 212), val, fill=col, font=load_font("arialbd.ttf", 34))

    # Chart panel
    d.rectangle([28, 304, 996, 588], fill="#181B1F", outline="#2E323B", width=2)
    d.text((48, 318), "CPU Utilization (%) - worker-api-03", fill="#CBD5E1", font=f_head)
    for pct, py in [("100%", 360), ("50%", 450), ("0%", 540)]:
        d.line([(95, py), (965, py)], fill="#272A32", width=1)
        d.text((42, py - 10), pct, fill="#64748B", font=f_body)

    pts = [
        (110, 515), (210, 505), (310, 500), (410, 495),
        (510, 488), (610, 410), (700, 370), (760, 372), (860, 445), (945, 455),
    ]
    d.line(pts, fill="#F97316", width=5)
    d.ellipse([692, 362, 708, 378], fill="#EF4444")
    d.text((645, 338), "14:20 (94%)", fill="#FCA5A5", font=f_body)

    times = [("14:00", 100), ("14:10", 360), ("14:20", 675), ("14:30", 900)]
    for t, tx in times:
        d.text((tx, 552), t, fill="#94A3B8", font=f_body)

    path = out_dir / "02_grafana_dashboard.png"
    img.save(path)
    return path


def make_arch(out_dir: Path) -> Path:
    img = Image.new("RGB", (1024, 580), "#F8FAFC")
    d = ImageDraw.Draw(img)
    f_title = load_font("arialbd.ttf", 24)
    f_box = load_font("arialbd.ttf", 20)
    f_sub = load_font("arial.ttf", 17)

    d.text((34, 24), "Arsitektur Local LLM Router (Target Phase 4)", fill="#0F172A", font=f_title)

    def box(x1: int, y1: int, x2: int, y2: int, fill: str, border: str, t1: str, t2: str) -> None:
        d.rectangle([x1, y1, x2, y2], fill=fill, outline=border, width=3)
        d.text((x1 + 18, y1 + 20), t1, fill="#0F172A", font=f_box)
        d.text((x1 + 18, y1 + 52), t2, fill="#334155", font=f_sub)

    box(40, 220, 220, 330, "#DBEAFE", "#2563EB", "Client App", "HTTP / OpenAI API")
    box(290, 210, 540, 340, "#FEF3C7", "#D97706", "Rust Axum Router", "Classifier + Policy")
    box(630, 100, 960, 200, "#DCFCE7", "#16A34A", "Fast Path: Qwen3.5-9B", "llama-server CUDA (48 tok/s)")
    box(630, 235, 960, 335, "#EDE9FE", "#7C3AED", "Heavy Path: Qwen3.6-35B-A3B", "RustingStrata Vulkan (ngram)")
    box(630, 385, 960, 485, "#FFE4E6", "#E11D48", "Semantic Cache (ORT)", "ONNX Runtime Embeddings")

    # Arrows
    d.line([(220, 275), (290, 275)], fill="#0F172A", width=4)
    d.line([(540, 245), (630, 150)], fill="#16A34A", width=4)
    d.line([(540, 275), (630, 285)], fill="#7C3AED", width=4)
    d.line([(415, 340), (415, 435), (630, 435)], fill="#E11D48", width=4)
    d.text((435, 405), "Cache Lookup", fill="#BE123C", font=f_sub)

    path = out_dir / "03_arch_diagram.png"
    img.save(path)
    return path


def make_code_error(out_dir: Path) -> Path:
    img = Image.new("RGB", (980, 500), "#0D1117")
    d = ImageDraw.Draw(img)
    f_mono = load_font("consola.ttf", 20)
    f_bold = load_font("consola.ttf", 22)

    d.rectangle([0, 0, 980, 44], fill="#161B22")
    d.text((20, 11), "Windows PowerShell  -  cargo build --release", fill="#8B949E", font=f_mono)

    lines = [
        ("PS D:\\Project\\rust-router> cargo check", "#E6EDF3"),
        ("error[E0382]: borrow of moved value: `payload`", "#F85149"),
        ("  --> src\\router.rs:14:24", "#58A6FF"),
        ("   |", "#8B949E"),
        ("10 |     let payload = body.prompt.clone();", "#E6EDF3"),
        ("11 |     // first dispatch moves ownership", "#8B949E"),
        ("12 |     send_request(payload);", "#E6EDF3"),
        ("   |                  ------- value moved here", "#79C0FF"),
        ("13 |", "#8B949E"),
        ("14 |     log_audit(&payload);", "#E6EDF3"),
        ("   |               ^^^^^^^^ value borrowed here after move", "#F85149"),
        ("   |", "#8B949E"),
        ("help: consider cloning the value if performance allows: payload.clone()", "#3FB950"),
    ]
    y = 66
    for txt, col in lines:
        font = f_bold if txt.startswith("error[") else f_mono
        d.text((24, y), txt, fill=col, font=font)
        y += 31

    path = out_dir / "04_code_error_screenshot.png"
    img.save(path)
    return path


def main() -> None:
    out_dir = Path(r"D:\Project\llm-experiments\vlm\images")
    out_dir.mkdir(parents=True, exist_ok=True)
    for fn in (make_invoice, make_grafana, make_arch, make_code_error):
        p = fn(out_dir)
        print("Created:", p)


if __name__ == "__main__":
    main()

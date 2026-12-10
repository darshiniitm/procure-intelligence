"""Render a synthetic *scanned* invoice (image-only PDF, slight skew + noise).

Needs Pillow and a TrueType font. Run: python generate_pdf.py [path/to/font.ttf]
The output is committed, so CI never needs a font.
"""

import json
import random
import sys
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).parent
FONT = sys.argv[1] if len(sys.argv) > 1 else "/System/Library/Fonts/Supplemental/Arial.ttf"
LINES = [
    ("Corrugated box 40x30", 400, Decimal("0.85")),
    ("Pallet wrap 500mm", 60, Decimal("6.40")),
    ("Packing tape 48mm", 144, Decimal("1.15")),
    ("Bubble wrap roll 50m", 25, Decimal("18.90")),
    ("Edge protectors 1m", 300, Decimal("0.42")),
]
rnd = random.Random(7)
W, H = 1654, 2339  # A4 at 200 dpi
img = Image.new("L", (W, H), 255)
d = ImageDraw.Draw(img)
f = lambda n: ImageFont.truetype(FONT, n)  # noqa: E731

d.text((120, 120), "WAYNE PACKAGING INC", font=f(54), fill=20)
d.text((120, 190), "1200 Industrial Way, Columbus, OH 43215", font=f(30), fill=60)
d.text((1100, 120), "INVOICE", font=f(60), fill=20)
d.text((1100, 200), "Invoice No: INV-2026-0417", font=f(30), fill=40)
d.text((1100, 245), "Date: 14/03/2026", font=f(30), fill=40)
d.text((1100, 290), "PO Number: PO-1042", font=f(30), fill=40)
d.text((120, 330), "Bill to: Initech Pvt Ltd", font=f(32), fill=40)

y = 480
cols = [120, 820, 1000, 1250]
for x, h in zip(cols, ["Description", "Qty", "Unit Price", "Amount"], strict=True):
    d.text((x, y), h, font=f(32), fill=10)
d.line((120, y + 50, 1530, y + 50), fill=20, width=3)
total = Decimal(0)
for i, (desc, qty, price) in enumerate(LINES):
    amt = (qty * price).quantize(Decimal("0.01"))
    total += amt
    yy = y + 80 + i * 60
    d.text((cols[0], yy), desc, font=f(32), fill=20)
    d.text((cols[1], yy), str(qty), font=f(32), fill=20)
    d.text((cols[2], yy), f"{price:.2f}", font=f(32), fill=20)
    d.text((cols[3], yy), f"{amt:,.2f}", font=f(32), fill=20)
yy = y + 80 + len(LINES) * 60 + 30
d.line((1000, yy - 10, 1530, yy - 10), fill=20, width=2)
d.text((1000, yy), "Total Due (USD)", font=f(34), fill=10)
d.text((1330, yy), f"{total:,.2f}", font=f(34), fill=10)
d.text((120, H - 200), "Payment terms: net 30", font=f(28), fill=80)

img = img.rotate(0.6, resample=Image.BICUBIC, fillcolor=250)  # scanner skew
px = img.load()
for _ in range(25000):
    px[rnd.randrange(W), rnd.randrange(H)] = rnd.randint(120, 200)  # speckle
img = img.filter(ImageFilter.GaussianBlur(0.6))
img.convert("RGB").save(OUT / "scanned_invoice.pdf", resolution=200)

exp = json.loads((OUT / "expected.json").read_text())
exp["scanned_invoice.pdf"] = {"rows": len(LINES), "currency": "USD", "total": str(total)}
(OUT / "expected.json").write_text(json.dumps(exp, indent=2))
print(exp["scanned_invoice.pdf"])

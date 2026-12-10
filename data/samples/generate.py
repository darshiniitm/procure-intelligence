"""Generate deterministic synthetic spend files + expected totals. Run: python generate.py"""

import csv
import json
import random
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import openpyxl

OUT = Path(__file__).parent
rnd = random.Random(42)
SUPPLIERS = ["Acme Industrial Supplies Ltd", "Globex Corporation", "Initech Pvt Ltd",
             "Umbrella Logistics GmbH", "Stark Fasteners LLC", "Wayne Packaging Inc"]
ITEMS = [("Steel hammer 500g", "EA", 12.5), ("Safety gloves M", "PR", 3.2),
         ("Corrugated box 40x30", "EA", 0.85), ("Hex bolt M10 x 50", "EA", 0.12),
         ("Pallet wrap 500mm", "RL", 6.4), ("Diesel (bulk)", "L", 1.05)]


def lines(n: int, currency: str) -> list[dict]:
    out = []
    for i in range(n):
        item, unit, price = rnd.choice(ITEMS)
        qty = rnd.randint(1, 500)
        p = round(price * rnd.uniform(0.9, 1.15), 2)
        out.append({
            "supplier": rnd.choice(SUPPLIERS), "description": item, "qty": qty, "unit": unit,
            "unit_price": p, "amount": round(qty * p, 2), "currency": currency,
            "date": date(2026, 1, 1) + timedelta(days=rnd.randint(0, 300)),
            "gl": rnd.choice(["5010", "5020", "6100"]), "po": f"PO-{1000 + i}",
        })
    return out


# 1. clean CSV (USD)
clean = lines(120, "USD")
with open(OUT / "clean_spend.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Supplier", "Description", "Quantity", "UoM", "Unit Price", "Amount", "Currency",
                "Invoice Date", "GL Code", "PO Number"])
    for r in clean:
        w.writerow([r["supplier"], r["description"], r["qty"], r["unit"], r["unit_price"],
                    r["amount"], r["currency"], r["date"].isoformat(), r["gl"], r["po"]])

# 2. messy XLSX: title rows, odd headers, text numbers with separators, symbols, total row
messy = lines(80, "INR")
wb = openpyxl.Workbook()
ws = wb.active
ws.append(["Plant 2 - Purchase register FY26"])
ws.append([])
ws.append(["Vendor Name", "Item", "Qty", "Rate", "Value (INR)", "Posting Date", "PO No."])
skipped_total = Decimal(0)
for r in messy:
    ws.append([r["supplier"].upper(), r["description"], r["qty"], f"₹{r['unit_price']:,.2f}",
               f"{r['amount']:,.2f}", r["date"].strftime("%d/%m/%Y"), r["po"]])
ws.append([])
ws.append(["Grand Total", None, None, None, f"{sum(Decimal(str(r['amount'])) for r in messy):,.2f}"])
wb.save(OUT / "messy_spend.xlsx")

expected = {
    "clean_spend.csv": {"rows": len(clean), "currency": "USD",
                        "total": str(sum(Decimal(str(r["amount"])) for r in clean))},
    "messy_spend.xlsx": {"rows": len(messy), "currency": "INR",
                         "total": str(sum(Decimal(str(r["amount"])) for r in messy))},
}
(OUT / "expected.json").write_text(json.dumps(expected, indent=2))
print(expected)

"""Read CSV/XLSX, propose a column mapping, and parse rows into canonical spend lines."""

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, BinaryIO, Literal

import openpyxl
from dateutil import parser as dateparser
from pydantic import BaseModel, Field

CANONICAL = [
    "supplier", "description", "quantity", "unit", "unit_price", "amount", "currency",
    "date", "gl_code", "cost_center", "po", "invoice",
]  # fmt: skip

SYNONYMS: dict[str, list[str]] = {
    "supplier": ["supplier", "vendor", "vendor name", "supplier name", "payee", "seller"],
    "description": ["description", "item", "item description", "material", "product",
                    "line description", "particulars", "service"],
    "quantity": ["quantity", "qty", "units", "volume"],
    "unit": ["uom", "unit", "unit of measure", "um"],
    "unit_price": ["unit price", "price", "rate", "unit cost", "price per unit"],
    "amount": ["amount", "value", "total", "line total", "net amount", "spend", "cost",
               "invoice amount", "line amount", "ext price"],
    "currency": ["currency", "curr", "ccy"],
    "date": ["date", "invoice date", "posting date", "doc date", "transaction date",
             "order date", "payment date"],
    "gl_code": ["gl code", "gl", "gl account", "account", "ledger", "account code"],
    "cost_center": ["cost center", "cost centre", "department", "dept", "business unit", "bu"],
    "po": ["po", "po number", "po no", "po no.", "purchase order", "order number"],
    "invoice": ["invoice", "invoice number", "invoice no", "inv no", "invoice #", "bill number"],
}  # fmt: skip


class Mapping(BaseModel):
    """canonical field -> source column header (None when absent)."""

    header_row: int = Field(ge=0, description="0-based index of the header row")
    fields: dict[str, str | None]
    default_currency: str | None = None
    date_dayfirst: bool = True


class MappingProposal(BaseModel):
    """Schema the LLM must return when asked to fill gaps."""

    fields: dict[str, str | None]
    default_currency: str | None = None
    date_dayfirst: bool = True


Row = list[Any]


def read_rows(f: BinaryIO, kind: Literal["csv", "xlsx"]) -> list[Row]:
    f.seek(0)
    if kind == "xlsx":
        wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
        ws = wb.worksheets[0]
        return [list(r) for r in ws.iter_rows(values_only=True)]
    raw = f.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    return [list(r) for r in csv.reader(io.StringIO(text), dialect)]


def _s(v: Any) -> str:
    return "" if v is None else str(v).strip()


def detect_header_row(rows: list[Row]) -> int:
    """First row with >=3 non-empty text cells that is followed by a row of similar width."""
    for i, r in enumerate(rows[:30]):
        cells = [_s(c) for c in r]
        texty = [c for c in cells if c and not re.fullmatch(r"[\d.,\s$€£₹%-]+", c)]
        if len(texty) >= 3:
            return i
    return 0


def headers_of(rows: list[Row], header_row: int) -> list[str]:
    return [_s(c) for c in rows[header_row]] if rows else []


def _norm(h: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\(.*?\)", "", h.lower())).strip()


def rule_mapping(rows: list[Row]) -> Mapping:
    hr = detect_header_row(rows)
    headers = headers_of(rows, hr)
    fields: dict[str, str | None] = {k: None for k in CANONICAL}
    used: set[str] = set()
    for canon in CANONICAL:
        for h in headers:
            if h and h not in used and _norm(h) in SYNONYMS[canon]:
                fields[canon] = h
                used.add(h)
                break
    # "Value (INR)" style headers carry the currency in brackets.
    cur = None
    for h in headers:
        m = re.search(r"\(([A-Z]{3})\)", h)
        if m and fields["amount"] == h:
            cur = m.group(1)
    return Mapping(header_row=hr, fields=fields, default_currency=cur, date_dayfirst=True)


def missing_required(m: Mapping) -> list[str]:
    miss = []
    if not m.fields.get("supplier"):
        miss.append("supplier")
    if not m.fields.get("amount") and not (m.fields.get("quantity") and m.fields.get("unit_price")):
        miss.append("amount")
    return miss


def validate_mapping(m: Mapping, headers: list[str]) -> list[str]:
    """Return problems; every mapped column must exist in the file."""
    problems = [f"column '{c}' (for {k}) not found" for k, c in m.fields.items()
                if c and c not in headers]  # fmt: skip
    problems += [f"required field missing: {k}" for k in missing_required(m)]
    problems += [f"unknown field: {k}" for k in m.fields if k not in CANONICAL]
    return problems


# ---- value parsing -------------------------------------------------------------------------

SYMBOL_CCY = {"$": "USD", "€": "EUR", "£": "GBP", "₹": "INR", "¥": "JPY"}


def parse_number(v: Any) -> Decimal | None:
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, int | float | Decimal):
        return Decimal(str(v))
    s = str(v).strip()
    neg = s.startswith("(") and s.endswith(")") or s.endswith("-") or s.startswith("-")
    s = re.sub(r"[^\d.,]", "", s)
    if not s or not re.search(r"\d", s):
        return None
    if "," in s and "." in s:
        # whichever separator comes last is the decimal point
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = head.replace(",", "") + "." + tail if len(tail) in (1, 2) else s.replace(",", "")
    try:
        d = Decimal(s)
    except InvalidOperation:
        return None
    return -d if neg else d


def parse_date(v: Any, dayfirst: bool) -> date | None:
    if v is None or v == "":
        return None
    if isinstance(v, date):
        return v.date() if hasattr(v, "date") else v
    try:
        parsed: date = dateparser.parse(str(v), dayfirst=dayfirst).date()
        return parsed
    except (ValueError, OverflowError):
        return None


def currency_symbol(v: Any) -> str | None:
    s = _s(v)
    for sym, code in SYMBOL_CCY.items():
        if sym in s:
            return code
    return None


# ---- parsing -------------------------------------------------------------------------------


@dataclass
class ParsedLine:
    row_ref: str
    payload: dict[str, Any]
    supplier_raw: str | None
    description: str | None
    quantity: Decimal | None
    unit: str | None
    unit_price: Decimal | None
    amount: Decimal
    currency: str
    spend_date: date | None
    gl_code: str | None
    cost_center: str | None
    po_number: str | None
    invoice_number: str | None


@dataclass
class ParseResult:
    lines: list[ParsedLine] = field(default_factory=list)
    skipped: list[tuple[str, str, dict[str, Any]]] = field(
        default_factory=list
    )  # ref, why, payload
    rows_seen: int = 0


TOTAL_RE = re.compile(r"\s*(grand\s+total|sub\s*-?\s*total|total)\s*:?\s*", re.I)  # whole cell


def parse_rows(rows: list[Row], m: Mapping, fallback_currency: str) -> ParseResult:
    headers = headers_of(rows, m.header_row)
    idx = {k: headers.index(c) for k, c in m.fields.items() if c and c in headers}
    res = ParseResult()

    def get(r: Row, k: str) -> Any:
        i = idx.get(k)
        return r[i] if i is not None and i < len(r) else None

    for n, r in enumerate(rows[m.header_row + 1 :], start=m.header_row + 2):  # n is 1-based row
        if not any(_s(c) for c in r):
            continue
        res.rows_seen += 1
        ref = f"row {n}"
        payload = {
            h: (None if c is None else str(c)) for h, c in zip(headers, r, strict=False) if h
        }
        supplier = _s(get(r, "supplier")) or None
        # A whole-cell "Total"/"Grand total" label (never a supplier name like "Total Energies").
        if any(TOTAL_RE.fullmatch(_s(c)) for c in r[:2]):
            res.skipped.append((ref, "total_row", payload))
            continue
        qty, price = parse_number(get(r, "quantity")), parse_number(get(r, "unit_price"))
        amount = parse_number(get(r, "amount"))
        if amount is None and qty is not None and price is not None:
            amount = (qty * price).quantize(Decimal("0.01"))
        if amount is None:
            res.skipped.append((ref, "no_amount", payload))
            continue
        cur = (
            _s(get(r, "currency")).upper()
            or currency_symbol(get(r, "amount"))
            or currency_symbol(get(r, "unit_price"))
            or m.default_currency
            or fallback_currency
        )
        res.lines.append(
            ParsedLine(
                row_ref=ref,
                payload=payload,
                supplier_raw=supplier,
                description=_s(get(r, "description")) or None,
                quantity=qty,
                unit=_s(get(r, "unit")) or None,
                unit_price=price,
                amount=amount,
                currency=cur,
                spend_date=parse_date(get(r, "date"), m.date_dayfirst),
                gl_code=_s(get(r, "gl_code")) or None,
                cost_center=_s(get(r, "cost_center")) or None,
                po_number=_s(get(r, "po")) or None,
                invoice_number=_s(get(r, "invoice")) or None,
            )
        )
    return res

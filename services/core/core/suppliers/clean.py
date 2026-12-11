"""Rule-based supplier name cleaning. Pure, deterministic, no I/O."""

import re
import unicodedata

# Legal-form words dropped from the END of a name (repeatedly, so "Foo Pvt Ltd" loses both).
LEGAL_SUFFIXES = {
    "ltd", "limited", "pvt", "private", "inc", "incorporated", "corp", "corporation", "co",
    "company", "llc", "llp", "lp", "plc", "gmbh", "ag", "sa", "srl", "spa", "bv", "nv", "ab",
    "as", "oy", "pty", "pte", "sdn", "bhd", "kg", "ug", "de", "cv", "sarl", "oyj", "kk",
}  # fmt: skip


def clean_name(raw: str) -> str:
    s = unicodedata.normalize("NFKD", raw)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"\b(?:[a-z]\.){2,}[a-z]?\.?", lambda m: re.sub(r"\.", "", m.group()), s)  # L.L.C.
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()  # punctuation and whitespace
    words = s.split()
    while len(words) > 1 and words[-1] in LEGAL_SUFFIXES:
        words.pop()
    if len(words) > 1 and words[0] == "the":
        words.pop(0)
    return " ".join(words) or re.sub(r"\s+", " ", raw.strip().lower())

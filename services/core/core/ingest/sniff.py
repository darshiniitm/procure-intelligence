import zipfile
from typing import BinaryIO


def detect_kind(f: BinaryIO, filename: str) -> str | None:
    """Return 'pdf' | 'xlsx' | 'csv' from content (not just the extension), else None."""
    f.seek(0)
    head = f.read(8)
    f.seek(0)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if head.startswith(b"%PDF"):
        return "pdf" if ext == "pdf" else None
    if head.startswith(b"PK"):
        try:
            with zipfile.ZipFile(f) as z:
                names = z.namelist()
        except zipfile.BadZipFile:
            return None
        finally:
            f.seek(0)
        return "xlsx" if ext == "xlsx" and any(n.startswith("xl/") for n in names) else None
    if ext == "csv":
        sample = f.read(4096)
        f.seek(0)
        if b"\x00" in sample:
            return None
        return "csv"
    return None

from pathlib import Path
from typing import Any

import jwt
from fastapi.testclient import TestClient

SAMPLES = Path(__file__).parents[3] / "data" / "samples"
SECRET = "test-secret-test-secret-test-secret"


def hdr(p: dict[str, str]) -> dict[str, str]:
    tok = jwt.encode(
        {"sub": p["user_id"], "tenant_id": p["tenant_id"], "exp": 4102444800},
        SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {tok}"}


def upload(c: TestClient, who: dict[str, str], name: str, data: bytes | None = None) -> Any:
    data = data if data is not None else (SAMPLES / name).read_bytes()
    return c.post("/files", files={"file": (name, data)}, headers=hdr(who))

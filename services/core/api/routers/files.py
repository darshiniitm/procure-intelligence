import hashlib
import tempfile
from typing import Annotated, Any, BinaryIO, cast

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import text

from api.deps import Ctx, get_ctx, require_uploader
from core.audit.log import record
from core.config import get_settings
from core.db.tenant import tenant_conn
from core.ingest import service
from core.ingest.sniff import detect_kind
from core.ingest.tabular import Mapping, headers_of, read_rows, rule_mapping, validate_mapping
from core.queue import defer
from core.storage import get_storage

router = APIRouter()
MIME = {
    "csv": "text/csv",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}
COLS = "id, filename, kind, size_bytes, status, created_at"


def _row(r: Any) -> dict[str, Any]:
    return {k: (str(v) if k in ("id", "created_at") else v) for k, v in r._mapping.items()}


@router.post("/files", status_code=201)
def upload(file: UploadFile, ctx: Annotated[Ctx, Depends(require_uploader)]) -> dict[str, Any]:
    limit = get_settings().max_upload_bytes
    h, size = hashlib.sha256(), 0
    with tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024) as tmp:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                raise HTTPException(413, f"file exceeds {limit // (1024 * 1024)} MB limit")
            h.update(chunk)
            tmp.write(chunk)
        if size == 0:
            raise HTTPException(400, "empty file")
        name = (file.filename or "upload").replace("/", "_").replace("\\", "_")[:200]
        kind = detect_kind(cast(BinaryIO, tmp), name)
        if kind is None:
            raise HTTPException(415, "only CSV, XLSX and PDF files are accepted")
        sha = h.hexdigest()
        key = f"{ctx.tenant_id}/{sha}"
        with tenant_conn(ctx.tenant_id) as conn:
            dup = conn.execute(
                text(f"SELECT {COLS} FROM source_file WHERE sha256 = :s"), {"s": sha}
            ).one_or_none()
            if dup is not None:
                return {**_row(dup), "duplicate": True}
            storage = get_storage()
            if not storage.exists(key):
                tmp.seek(0)
                storage.put(key, cast(BinaryIO, tmp))
            row = conn.execute(
                text(
                    "INSERT INTO source_file (tenant_id, filename, mime, kind, sha256, size_bytes, "
                    "storage_key, uploaded_by) VALUES (current_setting('app.tenant_id')::uuid, "
                    f":n, :m, :k, :s, :z, :key, :u) RETURNING {COLS}"
                ),
                {"n": name, "m": MIME[kind], "k": kind, "s": sha, "z": size, "key": key,
                 "u": ctx.user_id},
            ).one()  # fmt: skip
            record(conn, actor_type="user", actor_id=ctx.user_id, action="file.uploaded",
                   target_type="source_file", target_id=str(row.id),
                   detail={"filename": name, "kind": kind, "sha256": sha})  # fmt: skip
    defer("analyze_file", tenant_id=ctx.tenant_id, file_id=str(row.id), user_id=ctx.user_id)
    return {**_row(row), "duplicate": False}


@router.get("/files")
def list_files(ctx: Annotated[Ctx, Depends(get_ctx)]) -> list[dict[str, Any]]:
    rows = ctx.conn.execute(text(f"SELECT {COLS} FROM source_file ORDER BY created_at DESC"))
    return [_row(r) for r in rows]


def _file_or_404(ctx: Ctx, file_id: str) -> Any:
    f = service.get_file(ctx.conn, file_id)
    if f is None:
        raise HTTPException(404, "file not found")
    return f


@router.get("/files/{file_id}")
def file_detail(file_id: str, ctx: Annotated[Ctx, Depends(get_ctx)]) -> dict[str, Any]:
    f = _file_or_404(ctx, file_id)
    job = ctx.conn.execute(
        text(
            "SELECT kind, status, error, stats_json FROM ingest_job WHERE source_file_id = :i "
            "ORDER BY created_at DESC LIMIT 1"
        ),
        {"i": file_id},
    ).one_or_none()
    return {
        "id": str(f.id), "filename": f.filename, "kind": f.kind, "status": f.status,
        "size_bytes": f.size_bytes,
        "job": None if job is None else {"kind": job.kind, "status": job.status,
                                         "error": job.error, "stats": job.stats_json},
    }  # fmt: skip


@router.get("/files/{file_id}/preview")
def preview(file_id: str, ctx: Annotated[Ctx, Depends(get_ctx)]) -> dict[str, Any]:
    f = _file_or_404(ctx, file_id)
    if f.kind == "pdf":
        raise HTTPException(400, "PDF files have no column mapping")
    with get_storage().open(f.storage_key) as fh:
        rows = read_rows(fh, cast(Any, f.kind))
    saved = ctx.conn.execute(
        text("SELECT mapping_json, proposed_by, confirmed_at FROM column_mapping "
             "WHERE source_file_id = :i"),
        {"i": file_id},
    ).one_or_none()  # fmt: skip
    m = Mapping.model_validate(saved.mapping_json) if saved else rule_mapping(rows)
    return {
        "header_row": m.header_row,
        "headers": headers_of(rows, m.header_row),
        "rows": [[None if c is None else str(c) for c in r]
                 for r in rows[m.header_row + 1 : m.header_row + 11]],
        "mapping": m.model_dump(),
        "proposed_by": saved.proposed_by if saved else "rules",
        "confirmed": bool(saved and saved.confirmed_at),
    }  # fmt: skip


@router.post("/files/{file_id}/mapping", status_code=202)
def confirm_mapping(
    file_id: str, body: Mapping, ctx: Annotated[Ctx, Depends(require_uploader)]
) -> dict[str, str]:
    f = _file_or_404(ctx, file_id)
    if f.kind == "pdf":
        raise HTTPException(400, "PDF files have no column mapping")
    if f.status in ("analyzing", "queued", "processing"):
        raise HTTPException(409, f"file is {f.status}")
    with get_storage().open(f.storage_key) as fh:
        rows = read_rows(fh, cast(Any, f.kind))
    if body.header_row >= len(rows):
        raise HTTPException(422, "header_row is beyond the end of the file")
    problems = validate_mapping(body, headers_of(rows, body.header_row))
    if problems:
        raise HTTPException(422, "; ".join(problems))
    with tenant_conn(ctx.tenant_id) as conn:
        conn.execute(
            text(
                "INSERT INTO column_mapping (source_file_id, tenant_id, mapping_json, proposed_by, "
                "confirmed_by, confirmed_at) VALUES (:f, current_setting('app.tenant_id')::uuid, "
                "CAST(:m AS jsonb), 'user', :u, now()) ON CONFLICT (source_file_id) DO UPDATE SET "
                "mapping_json = EXCLUDED.mapping_json, confirmed_by = EXCLUDED.confirmed_by, "
                "confirmed_at = EXCLUDED.confirmed_at"
            ),
            {"f": file_id, "m": body.model_dump_json(), "u": ctx.user_id},
        )
        service.set_status(conn, file_id, "queued")
        record(conn, actor_type="user", actor_id=ctx.user_id, action="mapping.confirmed",
               target_type="source_file", target_id=file_id,
               detail={"fields": body.fields})  # fmt: skip
    defer("import_file", tenant_id=ctx.tenant_id, file_id=file_id, user_id=ctx.user_id)
    return {"status": "queued"}


@router.get("/files/{file_id}/lines")
def lines(
    file_id: str, ctx: Annotated[Ctx, Depends(get_ctx)], limit: int = 100, offset: int = 0
) -> list[dict[str, Any]]:
    _file_or_404(ctx, file_id)
    rows = ctx.conn.execute(
        text(
            "SELECT s.id, r.row_ref, s.supplier_raw, s.item_description, s.quantity, s.unit_price, "
            "s.amount, s.currency, s.amount_base, s.spend_date FROM spend_line s "
            "JOIN raw_line r ON r.id = s.raw_line_id WHERE s.source_file_id = :f "
            "ORDER BY r.created_at, r.row_ref LIMIT :l OFFSET :o"
        ),
        {"f": file_id, "l": min(limit, 500), "o": offset},
    )
    return [{k: (v if isinstance(v, int | float | str | type(None)) else str(v))
             for k, v in r._mapping.items()} for r in rows]  # fmt: skip

import logging
from typing import Any

import procrastinate
from sqlalchemy import text

from core.config import get_settings
from core.db.tenant import tenant_conn
from core.ingest import service
from core.llm.client import LLMClient, build_default_client
from core.llm.recorder import db_recorder
from core.queue import QUEUE
from core.storage import get_storage

log = logging.getLogger(__name__)


def _llm_or_none(recorder: Any) -> LLMClient | None:
    s = get_settings()
    if not (s.ollama_api_key and s.llm_model_strong):
        return None
    return build_default_client(recorder)


def _extractor() -> Any:
    from core.ingest.pdf import DoclingExtractor

    return DoclingExtractor()


def run_pdf(tenant_id: str, file_id: str, user_id: str, extractor: Any = None) -> None:
    with tenant_conn(tenant_id) as conn:
        job = service.start_job(conn, file_id, "import")
        service.set_status(conn, file_id, "processing")
    try:
        with tenant_conn(tenant_id) as conn:
            stats = service.import_pdf(
                conn,
                get_storage(),
                file_id,
                user_id,
                extractor or _extractor(),
                _llm_or_none(db_recorder(conn)),
            )
            flagged = stats["low_confidence"] or stats["failed_pages"] or stats["total_mismatch"]
            service.set_status(conn, file_id, "needs_review" if flagged else "done")
            service.finish_job(conn, job, True, stats)
    except Exception as e:
        log.exception("pdf import failed")
        with tenant_conn(tenant_id) as conn:
            service.set_status(conn, file_id, "failed")
            service.finish_job(conn, job, False, {}, f"{type(e).__name__}: {e}"[:500])


def run_analyze(tenant_id: str, file_id: str, user_id: str) -> None:
    with tenant_conn(tenant_id) as conn:
        kind = conn.execute(
            text("SELECT kind FROM source_file WHERE id = :i"), {"i": file_id}
        ).scalar_one()
    if kind == "pdf":  # PDFs need no column mapping: extract straight away
        return run_pdf(tenant_id, file_id, user_id)
    with tenant_conn(tenant_id) as conn:
        job = service.start_job(conn, file_id, "analyze")
        service.set_status(conn, file_id, "analyzing")
    try:
        with tenant_conn(tenant_id) as conn:
            stats = service.analyze_tabular(
                conn, get_storage(), file_id, _llm_or_none(db_recorder(conn))
            )
            service.set_status(conn, file_id, "awaiting_mapping")
            service.finish_job(conn, job, True, stats)
    except Exception as e:
        log.exception("analyze failed")
        with tenant_conn(tenant_id) as conn:
            service.set_status(conn, file_id, "failed")
            service.finish_job(conn, job, False, {}, f"{type(e).__name__}: {e}"[:500])


def run_import(tenant_id: str, file_id: str, user_id: str) -> None:
    with tenant_conn(tenant_id) as conn:
        job = service.start_job(conn, file_id, "import")
        service.set_status(conn, file_id, "processing")
    try:
        with tenant_conn(tenant_id) as conn:
            stats = service.import_tabular(conn, get_storage(), file_id, user_id)
            review = stats["rows_skipped"].get("no_amount")
            service.set_status(conn, file_id, "needs_review" if review else "done")
            service.finish_job(conn, job, True, stats)
    except Exception as e:
        log.exception("import failed")
        with tenant_conn(tenant_id) as conn:
            service.set_status(conn, file_id, "failed")
            service.finish_job(conn, job, False, {}, f"{type(e).__name__}: {e}"[:500])


def register(app: procrastinate.App) -> None:
    app.task(name="analyze_file", queue=QUEUE)(run_analyze)
    app.task(name="import_file", queue=QUEUE)(run_import)

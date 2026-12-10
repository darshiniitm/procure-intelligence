from sqlalchemy import Connection, text

from core.llm.types import CallRecord, CallRecorder


def db_recorder(conn: Connection) -> CallRecorder:
    """Writes llm_call rows for the tenant bound to `conn` (app.tenant_id must be set)."""

    def record(r: CallRecord) -> None:
        conn.execute(
            text(
                "INSERT INTO llm_call (tenant_id, purpose, model, prompt_version, input_tokens, "
                "output_tokens, latency_ms, status, request_hash) VALUES "
                "(current_setting('app.tenant_id')::uuid, :p, :m, :v, :i, :o, :l, :s, :h)"
            ),
            {
                "p": r.purpose,
                "m": r.model,
                "v": r.prompt_version,
                "i": r.input_tokens,
                "o": r.output_tokens,
                "l": r.latency_ms,
                "s": r.status,
                "h": r.request_hash,
            },
        )

    return record

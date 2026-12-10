"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

type FileRow = { id: string; filename: string; kind: string; size_bytes: number; status: string };
type Detail = FileRow & {
  job: {
    kind: string;
    status: string;
    error: string | null;
    stats: Record<string, unknown>;
  } | null;
};
type Mapping = {
  header_row: number;
  fields: Record<string, string | null>;
  default_currency: string | null;
  date_dayfirst: boolean;
};
type Preview = { headers: string[]; rows: string[][]; mapping: Mapping; proposed_by: string };

const BUSY = ["uploaded", "analyzing", "queued", "processing"];
const FIELDS = [
  "supplier",
  "description",
  "quantity",
  "unit",
  "unit_price",
  "amount",
  "currency",
  "date",
  "gl_code",
  "cost_center",
  "po",
  "invoice",
];

export default function Uploads() {
  const [files, setFiles] = useState<FileRow[]>([]);
  const [sel, setSel] = useState<string | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [mapping, setMapping] = useState<Mapping | null>(null);
  const [msg, setMsg] = useState("");

  const [tick, setTick] = useState(0);
  const refresh = useCallback(() => setTick((t) => t + 1), []);

  // Poll every 2s; each tick re-fetches the list and the selected file.
  useEffect(() => {
    const t = setInterval(refresh, 2000);
    return () => clearInterval(t);
  }, [refresh]);

  useEffect(() => {
    fetch("/api/v1/files")
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setFiles(d));
    if (sel) {
      fetch(`/api/v1/files/${sel}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => d && setDetail(d));
    }
  }, [tick, sel]);

  useEffect(() => {
    if (detail?.status === "awaiting_mapping" || detail?.status === "failed") {
      if (detail.kind === "pdf") return;
      fetch(`/api/v1/files/${detail.id}/preview`)
        .then((r) => (r.ok ? r.json() : null))
        .then((p: Preview | null) => {
          if (p) {
            setPreview(p);
            setMapping(p.mapping);
          }
        });
    }
  }, [detail?.id, detail?.status, detail?.kind]);

  async function onUpload(fl: FileList | null) {
    if (!fl?.length) return;
    const fd = new FormData();
    fd.append("file", fl[0]);
    const r = await fetch("/api/upload", { method: "POST", body: fd });
    const j = await r.json();
    setMsg(r.ok ? (j.duplicate ? "Already uploaded." : "Uploaded.") : j.detail);
    if (r.ok) {
      setSel(j.id);
      setPreview(null);
    }
    refresh();
  }

  async function confirm() {
    if (!detail || !mapping) return;
    const r = await fetch(`/api/v1/files/${detail.id}/mapping`, {
      method: "POST",
      body: JSON.stringify(mapping),
    });
    setMsg(r.ok ? "Import started." : (await r.json()).detail);
    setPreview(null);
    refresh();
  }

  const stats = detail?.job?.stats as Record<string, unknown> | undefined;
  return (
    <main className="mx-auto max-w-4xl p-8">
      <Link href="/" className="text-sm underline">
        Home
      </Link>
      <h1 className="my-4 text-xl font-semibold">Spend files</h1>
      <label
        className="mb-4 block cursor-pointer border-2 border-dashed p-8 text-center"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          void onUpload(e.dataTransfer.files);
        }}
      >
        Drop a CSV, XLSX or PDF here (max 50 MB), or click to choose
        <input
          type="file"
          hidden
          accept=".csv,.xlsx,.pdf"
          onChange={(e) => void onUpload(e.target.files)}
        />
      </label>
      {msg && <p className="mb-2 text-sm">{msg}</p>}
      <table className="mb-6 w-full text-sm">
        <thead>
          <tr className="text-left">
            <th>File</th>
            <th>Type</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {files.map((f) => (
            <tr key={f.id} className={f.id === sel ? "bg-gray-100" : ""}>
              <td>
                <button
                  className="underline"
                  onClick={() => {
                    setSel(f.id);
                    setPreview(null);
                  }}
                >
                  {f.filename}
                </button>
              </td>
              <td>{f.kind}</td>
              <td>
                {f.status}
                {BUSY.includes(f.status) ? "…" : ""}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {detail && (
        <section>
          <h2 className="mb-2 font-medium">
            {detail.filename}: {detail.status}
          </h2>
          {detail.job?.error && <p className="text-red-600">{detail.job.error}</p>}
          {stats && detail.status !== "awaiting_mapping" && (
            <pre className="mb-4 overflow-x-auto bg-gray-50 p-2 text-xs">
              {JSON.stringify(stats, null, 2)}
            </pre>
          )}
          {preview && mapping && (
            <div>
              <p className="mb-2 text-sm">
                Check how your columns map to spend fields (proposed by {preview.proposed_by}).
              </p>
              <div className="mb-4 grid grid-cols-2 gap-2">
                {FIELDS.map((f) => (
                  <label key={f} className="flex items-center justify-between gap-2 text-sm">
                    {f}
                    <select
                      className="border p-1"
                      value={mapping.fields[f] ?? ""}
                      onChange={(e) =>
                        setMapping({
                          ...mapping,
                          fields: { ...mapping.fields, [f]: e.target.value || null },
                        })
                      }
                    >
                      <option value="">(none)</option>
                      {preview.headers.filter(Boolean).map((h) => (
                        <option key={h}>{h}</option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
              <label className="mb-4 block text-sm">
                <input
                  type="checkbox"
                  checked={mapping.date_dayfirst}
                  onChange={(e) => setMapping({ ...mapping, date_dayfirst: e.target.checked })}
                />{" "}
                Dates are day-first (DD/MM/YYYY)
              </label>
              <div className="mb-4 overflow-x-auto">
                <table className="text-xs">
                  <thead>
                    <tr>
                      {preview.headers.map((h, i) => (
                        <th key={i} className="border px-1">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {preview.rows.map((r, i) => (
                      <tr key={i}>
                        {r.map((c, j) => (
                          <td key={j} className="border px-1">
                            {c}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <button className="bg-black p-2 text-white" onClick={() => void confirm()}>
                Confirm mapping and import
              </button>
            </div>
          )}
        </section>
      )}
    </main>
  );
}

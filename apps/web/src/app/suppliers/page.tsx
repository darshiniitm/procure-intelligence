"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

type Supplier = {
  id: string;
  display_name: string;
  aliases: number;
  lines: number;
  spend_base: number;
  needs_review: boolean;
};
type Alias = {
  id: string;
  alias_clean: string;
  example_raw: string;
  source: string;
  similarity: number | null;
  reason: string | null;
  lines: number;
};
type Detail = { id: string; display_name: string; aliases: Alias[] };
type Review = {
  id: string;
  pair: { a_name: string; b_name: string; similarity: number; reason: string };
  a_display: string | null;
  b_display: string | null;
};

async function call(method: string, url: string, body?: unknown) {
  const r = await fetch(url, {
    method,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const j = await r.json().catch(() => ({}));
  return { ok: r.ok, data: j };
}

export default function Suppliers() {
  const [rows, setRows] = useState<Supplier[]>([]);
  const [review, setReview] = useState<Review[]>([]);
  const [picked, setPicked] = useState<string[]>([]);
  const [sel, setSel] = useState<string | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [aliasPick, setAliasPick] = useState<string[]>([]);
  const [name, setName] = useState("");
  const [msg, setMsg] = useState("");
  const [tick, setTick] = useState(0);
  const refresh = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => {
    fetch("/api/v1/suppliers")
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setRows(d));
    fetch("/api/v1/suppliers/review")
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setReview(d));
    if (sel) {
      fetch(`/api/v1/suppliers/${sel}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d: Detail | null) => {
          if (d) {
            setDetail(d);
            setName(d.display_name);
          } else {
            setSel(null);
            setDetail(null);
          }
        });
    }
  }, [tick, sel]);

  async function act(p: Promise<{ ok: boolean; data: { detail?: string } }>, done: string) {
    const r = await p;
    setMsg(r.ok ? done : (r.data.detail ?? "Failed."));
    if (r.ok) {
      setPicked([]);
      setAliasPick([]);
    }
    refresh();
  }

  const toggle = (list: string[], id: string) =>
    list.includes(id) ? list.filter((x) => x !== id) : [...list, id];

  return (
    <main className="mx-auto max-w-4xl p-8">
      <Link href="/" className="text-sm underline">
        Home
      </Link>
      <h1 className="my-4 text-xl font-semibold">Suppliers</h1>
      {msg && <p className="mb-2 text-sm">{msg}</p>}
      <div className="mb-4 flex gap-2 text-sm">
        <button
          className="border px-2 py-1"
          onClick={() => void act(call("POST", "/api/v1/suppliers/normalize"), "Grouping queued.")}
        >
          Re-run grouping
        </button>
        <button
          className="border px-2 py-1 disabled:opacity-40"
          disabled={picked.length < 2}
          onClick={() =>
            void act(
              call("POST", "/api/v1/suppliers/merge", {
                target_id: picked[0],
                source_ids: picked.slice(1),
              }),
              `Merged into ${rows.find((r) => r.id === picked[0])?.display_name}.`,
            )
          }
        >
          Merge selected ({picked.length}) into the first picked
        </button>
      </div>

      {review.length > 0 && (
        <section className="mb-6">
          <h2 className="mb-2 font-medium">Needs your decision</h2>
          <ul className="text-sm">
            {review.map((r) => (
              <li key={r.id} className="mb-2 border p-2">
                <b>{r.pair.a_name}</b> vs <b>{r.pair.b_name}</b> (similarity {r.pair.similarity};{" "}
                {r.pair.reason})
                <div className="mt-1 flex gap-2">
                  <button
                    className="border px-2"
                    onClick={() =>
                      void act(
                        call("POST", `/api/v1/suppliers/review/${r.id}/resolve`, {
                          action: "merge",
                        }),
                        "Merged.",
                      )
                    }
                  >
                    Same supplier
                  </button>
                  <button
                    className="border px-2"
                    onClick={() =>
                      void act(
                        call("POST", `/api/v1/suppliers/review/${r.id}/resolve`, {
                          action: "separate",
                        }),
                        "Kept separate.",
                      )
                    }
                  >
                    Different
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <table className="mb-6 w-full text-sm">
        <thead>
          <tr className="text-left">
            <th />
            <th>Supplier</th>
            <th>Names</th>
            <th>Lines</th>
            <th>Spend (base)</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.id} className={s.id === sel ? "bg-gray-100" : ""}>
              <td>
                <input
                  type="checkbox"
                  aria-label={`select ${s.display_name}`}
                  checked={picked.includes(s.id)}
                  onChange={() => setPicked(toggle(picked, s.id))}
                />
              </td>
              <td>
                <button className="underline" onClick={() => setSel(s.id)}>
                  {s.display_name}
                </button>
                {s.needs_review ? " ⚠" : ""}
              </td>
              <td>{s.aliases}</td>
              <td>{s.lines}</td>
              <td>{s.spend_base.toLocaleString()}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {detail && (
        <section>
          <h2 className="mb-2 font-medium">{detail.display_name}</h2>
          <div className="mb-3 flex gap-2 text-sm">
            <input
              className="border p-1"
              value={name}
              onChange={(e) => setName(e.target.value)}
              aria-label="display name"
            />
            <button
              className="border px-2"
              onClick={() =>
                void act(
                  call("PATCH", `/api/v1/suppliers/${detail.id}`, { display_name: name }),
                  "Renamed.",
                )
              }
            >
              Rename
            </button>
            <button
              className="border px-2 disabled:opacity-40"
              disabled={aliasPick.length === 0 || aliasPick.length >= detail.aliases.length}
              onClick={() =>
                void act(
                  call("POST", `/api/v1/suppliers/${detail.id}/split`, { alias_ids: aliasPick }),
                  "Split into a new supplier.",
                )
              }
            >
              Split selected names out
            </button>
          </div>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left">
                <th />
                <th>Seen as</th>
                <th>Grouped by</th>
                <th>Similarity</th>
                <th>Lines</th>
              </tr>
            </thead>
            <tbody>
              {detail.aliases.map((a) => (
                <tr key={a.id} title={a.reason ?? ""}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`select ${a.example_raw}`}
                      checked={aliasPick.includes(a.id)}
                      onChange={() => setAliasPick(toggle(aliasPick, a.id))}
                    />
                  </td>
                  <td>{a.example_raw}</td>
                  <td>{a.source}</td>
                  <td>{a.similarity == null ? "" : a.similarity.toFixed(3)}</td>
                  <td>{a.lines}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </main>
  );
}

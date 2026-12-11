"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { money, qs } from "@/lib/format";

type Line = {
  line_id: string;
  spend_date: string | null;
  supplier_name: string;
  category: string;
  item_description: string | null;
  quantity: number | null;
  amount_base: number;
  business_unit: string;
  filename: string;
  row_ref: string;
};
type Result = { total_lines: number; total_amount: number; rows: Line[] };
const PAGE = 100;

function Lines() {
  const sp = useSearchParams();
  const [res, setRes] = useState<Result | null>(null);
  const [page, setPage] = useState(0);
  const [err, setErr] = useState("");
  const base = sp.toString();

  useEffect(() => {
    fetch(`/api/v1/analytics/lines?${base}&limit=${PAGE}&offset=${page * PAGE}`)
      .then(async (r) => {
        if (!r.ok) throw new Error((await r.json()).detail ?? "request failed");
        setErr("");
        setRes(await r.json());
      })
      .catch((e) => setErr(String(e)));
  }, [base, page]);

  const shown = [...sp.entries()]
    .filter(([k]) => k !== "tab")
    .map(([k, v]) => `${k.replace("_", " ")}: ${v}`);
  return (
    <main className="mx-auto max-w-6xl p-8">
      <Link href="/dashboards" className="text-sm underline">
        Back to dashboards
      </Link>
      <h1 className="my-4 text-xl font-semibold">Spend lines</h1>
      {shown.length > 0 && <p className="mb-2 text-sm text-gray-600">{shown.join(" · ")}</p>}
      {err && <p className="text-red-600">{err}</p>}
      {res && (
        <>
          <p className="mb-3 text-sm">
            <b>{res.total_lines}</b> lines, <b>{money(res.total_amount)}</b>{" "}
            <a
              className="ml-4 underline"
              href={`/api/v1/analytics/export/lines?${qs(Object.fromEntries(sp.entries()))}`}
            >
              Export CSV
            </a>
          </p>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left">
                <th>Date</th>
                <th>Supplier</th>
                <th>Category</th>
                <th>Description</th>
                <th className="text-right">Qty</th>
                <th className="text-right">Amount</th>
                <th>Unit</th>
                <th>Source</th>
              </tr>
            </thead>
            <tbody>
              {res.rows.map((l) => (
                <tr key={l.line_id}>
                  <td>{l.spend_date}</td>
                  <td>{l.supplier_name}</td>
                  <td>{l.category}</td>
                  <td>{l.item_description}</td>
                  <td className="text-right">{l.quantity}</td>
                  <td className="text-right">{money(l.amount_base)}</td>
                  <td>{l.business_unit}</td>
                  <td>
                    <Link className="underline" href={`/source/${l.line_id}`}>
                      {l.filename} · {l.row_ref}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="mt-3 flex gap-4 text-sm">
            <button
              className="underline disabled:opacity-40"
              disabled={page === 0}
              onClick={() => setPage(page - 1)}
            >
              Previous
            </button>
            <span>
              Page {page + 1} of {Math.max(1, Math.ceil(res.total_lines / PAGE))}
            </span>
            <button
              className="underline disabled:opacity-40"
              disabled={(page + 1) * PAGE >= res.total_lines}
              onClick={() => setPage(page + 1)}
            >
              Next
            </button>
          </div>
        </>
      )}
    </main>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<main className="p-8">Loading…</main>}>
      <Lines />
    </Suspense>
  );
}

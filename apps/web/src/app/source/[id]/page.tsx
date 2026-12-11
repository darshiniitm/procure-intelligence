"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { money } from "@/lib/format";

type Source = {
  filename: string;
  kind: string;
  row_ref: string;
  source_row: Record<string, unknown>;
  supplier_raw: string | null;
  item_description: string | null;
  amount: number;
  currency: string;
  amount_base: number;
  spend_date: string | null;
  extract_confidence: number | null;
};

export default function SourcePage() {
  const { id } = useParams<{ id: string }>();
  const [s, setS] = useState<Source | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    fetch(`/api/v1/analytics/lines/${id}/source`).then(async (r) =>
      r.ok ? setS(await r.json()) : setErr((await r.json()).detail ?? "not found"),
    );
  }, [id]);
  return (
    <main className="mx-auto max-w-3xl p-8">
      <button className="text-sm underline" onClick={() => history.back()}>
        Back
      </button>
      <h1 className="my-4 text-xl font-semibold">Source of this line</h1>
      {err && <p className="text-red-600">{err}</p>}
      {s && (
        <>
          <p className="mb-3 text-sm">
            File <b>{s.filename}</b> ({s.kind}), {s.row_ref}. Parsed as{" "}
            {s.item_description ?? "(no description)"} from {s.supplier_raw}: {s.amount}{" "}
            {s.currency} ({money(s.amount_base)}), {s.spend_date ?? "no date"}.
            {s.extract_confidence != null && ` Extraction confidence ${s.extract_confidence}.`}
          </p>
          <table className="text-sm">
            <tbody>
              {Object.entries(s.source_row).map(([k, v]) => (
                <tr key={k}>
                  <th className="pr-4 text-left font-normal text-gray-600">{k}</th>
                  <td>{String(v ?? "")}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Link href="/uploads" className="mt-4 block text-sm underline">
            All spend files
          </Link>
        </>
      )}
    </main>
  );
}

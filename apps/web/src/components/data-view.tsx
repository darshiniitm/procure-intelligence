"use client";
import { useState } from "react";

type Json = string | number | boolean | null | Json[] | { [k: string]: Json };

const isRows = (v: Json): v is { [k: string]: Json }[] =>
  Array.isArray(v) &&
  v.length > 0 &&
  v.every((x) => x && typeof x === "object" && !Array.isArray(x));

function Table({ rows }: { rows: { [k: string]: Json }[] }) {
  const [all, setAll] = useState(false);
  const shown = all ? rows : rows.slice(0, 40);
  const cols = [...new Set(shown.flatMap((r) => Object.keys(r)))];
  return (
    <div className="overflow-x-auto">
      <table className="text-xs">
        <thead>
          <tr>
            {cols.map((c) => (
              <th key={c} className="border px-1 text-left font-medium">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {shown.map((r, i) => (
            <tr key={i}>
              {cols.map((c) => (
                <td key={c} className="border px-1">
                  {typeof r[c] === "object" ? JSON.stringify(r[c]) : String(r[c] ?? "")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > 40 && (
        <button className="mt-1 text-xs underline" onClick={() => setAll(!all)}>
          {all ? "Show first 40" : `Show all ${rows.length} rows`}
        </button>
      )}
    </div>
  );
}

// Renders any JSON from a case: tables for lists of records, key/values for objects, text for CSV.
export function DataView({ value }: { value: Json }) {
  if (value === null || value === undefined) return <span className="text-gray-500">nothing</span>;
  if (typeof value === "string")
    return (
      <pre className="max-h-64 overflow-auto bg-gray-50 p-1 text-xs whitespace-pre-wrap">
        {value || "(empty)"}
      </pre>
    );
  if (typeof value !== "object") return <span>{String(value)}</span>;
  if (isRows(value)) return <Table rows={value} />;
  if (Array.isArray(value))
    return value.length === 0 ? (
      <span className="text-gray-500">(empty list)</span>
    ) : (
      <span className="text-xs">{value.map((v) => JSON.stringify(v)).join(", ")}</span>
    );
  if (Object.keys(value).length === 0) return <span className="text-gray-500">(none)</span>;
  return (
    <dl className="space-y-1 text-xs">
      {Object.entries(value).map(([k, v]) => (
        <div key={k} className="flex gap-2">
          <dt className="w-28 shrink-0 text-gray-600">{k}</dt>
          <dd className="min-w-0 flex-1">
            <DataView value={v} />
          </dd>
        </div>
      ))}
    </dl>
  );
}

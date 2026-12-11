"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

type Cell = {
  dimension: string;
  value: string;
  cases: number;
  rated: number;
  mean_score: number | null;
  pass_rate: number | null;
  auto_pass_rate: number | null;
};
type Report = {
  overall: {
    cases: number;
    rated: number;
    mean_score: number | null;
    pass_rate: number | null;
    auto_pass_rate: number | null;
  };
  cells: Cell[];
  tags: Record<string, number>;
};
const f = (n: number | null, pct = false) =>
  n === null ? "-" : pct ? `${(n * 100).toFixed(0)}%` : n.toFixed(2);

function ReportView() {
  const run = useSearchParams().get("run");
  const [r, setR] = useState<Report | null>(null);
  useEffect(() => {
    if (run)
      fetch(`/api/v1/eval/runs/${run}/report`)
        .then((x) => (x.ok ? x.json() : null))
        .then(setR);
  }, [run]);
  return (
    <main className="mx-auto max-w-4xl p-8">
      <Link href="/eval" className="text-sm underline">
        Back to rating
      </Link>
      <h1 className="my-4 text-xl font-semibold">Quality report</h1>
      {r && (
        <>
          <p className="mb-4 text-sm">
            {r.overall.rated} of {r.overall.cases} rated · mean score{" "}
            <b>{f(r.overall.mean_score)}</b> · pass rate <b>{f(r.overall.pass_rate, true)}</b> ·
            automatic agreement {f(r.overall.auto_pass_rate, true)}
          </p>
          {Object.keys(r.tags).length > 0 && (
            <p className="mb-4 text-sm">
              Failure tags:{" "}
              {Object.entries(r.tags)
                .map(([t, n]) => `${t} ${n}`)
                .join(" · ")}
            </p>
          )}
          <p className="mb-2 text-xs text-gray-600">
            Worst first. Each row groups every case that used that value.
          </p>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left">
                <th>Dimension</th>
                <th>Value</th>
                <th className="text-right">Cases</th>
                <th className="text-right">Rated</th>
                <th className="text-right">Mean</th>
                <th className="text-right">Pass</th>
                <th className="text-right">Auto</th>
              </tr>
            </thead>
            <tbody>
              {r.cells.map((c) => (
                <tr key={c.dimension + c.value}>
                  <td>{c.dimension}</td>
                  <td>{c.value}</td>
                  <td className="text-right">{c.cases}</td>
                  <td className="text-right">{c.rated}</td>
                  <td className="text-right">{f(c.mean_score)}</td>
                  <td className="text-right">{f(c.pass_rate, true)}</td>
                  <td className="text-right">{f(c.auto_pass_rate, true)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </main>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<main className="p-8">Loading…</main>}>
      <ReportView />
    </Suspense>
  );
}

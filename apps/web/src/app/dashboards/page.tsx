"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useState } from "react";
import { FILTER_KEYS, money, pct, qs } from "@/lib/format";

type Row = Record<string, string | number | boolean | null>;
type Options = {
  business_units: string[];
  categories: { code: string; name: string; level: number }[];
};
type Summary = {
  total: number;
  lines: number;
  suppliers: number;
  unclassified: number;
  first_date: string | null;
  last_date: string | null;
};
type Tail = {
  suppliers: number;
  tail_suppliers: number;
  tail_amount: number;
  tail_share: number;
  rows: Row[];
};

const TABS = [
  ["category", "Spend by category"],
  ["suppliers", "Top suppliers"],
  ["count", "Suppliers per category"],
  ["price", "Price trend"],
  ["tail", "Tail spend"],
] as const;

function Bar({ value, max }: { value: number; max: number }) {
  return (
    <div className="h-3 w-40 bg-gray-100">
      <div className="h-3 bg-blue-600" style={{ width: `${max ? (value / max) * 100 : 0}%` }} />
    </div>
  );
}

function Dashboards() {
  const sp = useSearchParams();
  const router = useRouter();
  const tab = sp.get("tab") ?? "category";
  const filters = useMemo(
    () => Object.fromEntries(FILTER_KEYS.map((k) => [k, sp.get(k) ?? ""])),
    [sp],
  );
  const fq = qs(filters);
  const [opts, setOpts] = useState<Options | null>(null);
  const [sum, setSum] = useState<Summary | null>(null);
  const [data, setData] = useState<unknown>(null);
  const [item, setItem] = useState("");
  const [items, setItems] = useState<Row[]>([]);
  const [err, setErr] = useState("");

  function set(p: Record<string, string>) {
    const next = new URLSearchParams(sp.toString());
    for (const [k, v] of Object.entries(p)) v ? next.set(k, v) : next.delete(k);
    router.replace(`/dashboards?${next.toString()}`);
  }

  useEffect(() => {
    fetch("/api/v1/analytics/filters")
      .then((r) => (r.status === 401 ? router.push("/login") : r.ok ? r.json() : null))
      .then((d) => d && setOpts(d));
  }, [router]);

  useEffect(() => {
    const get = (path: string) =>
      fetch(`/api/v1/analytics/${path}`).then(async (r) => {
        if (!r.ok) throw new Error((await r.json()).detail ?? "request failed");
        return r.json();
      });
    const sep = fq ? `?${fq}` : "";
    const path = {
      category: "category-tree",
      suppliers: "top-suppliers",
      count: "supplier-count",
      tail: "tail-spend",
      price: "items",
    }[tab];
    get(`summary${sep}`)
      .then((d) => {
        setErr("");
        setSum(d);
      })
      .catch((e) => setErr(String(e)));
    if (tab === "price") {
      get(`items${sep}`)
        .then((d: Row[]) => {
          setItems(d);
          setItem((cur) => cur || String(d[0]?.item_key ?? ""));
        })
        .catch((e) => setErr(String(e)));
    } else {
      get(`${path}${sep}`)
        .then(setData)
        .catch((e) => setErr(String(e)));
    }
  }, [tab, fq]);

  useEffect(() => {
    if (tab !== "price" || !item) return;
    fetch(`/api/v1/analytics/price-trend?${qs({ ...filters, item_key: item })}`)
      .then((r) => (r.ok ? r.json() : []))
      .then(setData);
  }, [tab, item, fq]); // eslint-disable-line react-hooks/exhaustive-deps

  const lines = (extra: Record<string, string>) => `/lines?${qs({ ...filters, ...extra })}`;
  const exportName = {
    category: "category-tree",
    suppliers: "top-suppliers",
    count: "supplier-count",
    tail: "tail-spend",
    price: "price-trend",
  }[tab];
  const exportHref = `/api/v1/analytics/export/${exportName}?${qs({ ...filters, item_key: tab === "price" ? item : "" })}`;

  const rows = (Array.isArray(data) ? data : ((data as Tail | null)?.rows ?? [])) as Row[];
  const max = Math.max(0, ...rows.map((r) => Number(r.amount ?? 0)));

  return (
    <main className="mx-auto max-w-5xl p-8">
      <Link href="/" className="text-sm underline">
        Home
      </Link>
      <h1 className="my-4 text-xl font-semibold">Spend dashboards</h1>

      <div className="mb-4 flex flex-wrap items-end gap-3 text-sm">
        <label>
          From{" "}
          <input
            type="date"
            className="border p-1"
            value={filters.date_from}
            onChange={(e) => set({ date_from: e.target.value })}
          />
        </label>
        <label>
          To{" "}
          <input
            type="date"
            className="border p-1"
            value={filters.date_to}
            onChange={(e) => set({ date_to: e.target.value })}
          />
        </label>
        <label>
          Business unit{" "}
          <select
            className="border p-1"
            value={filters.business_unit}
            onChange={(e) => set({ business_unit: e.target.value })}
          >
            <option value="">All</option>
            {opts?.business_units.map((b) => (
              <option key={b}>{b}</option>
            ))}
          </select>
        </label>
        <label>
          Category{" "}
          <select
            className="border p-1"
            value={filters.category}
            onChange={(e) => set({ category: e.target.value })}
          >
            <option value="">All</option>
            <option value="UNCLASSIFIED">(unclassified)</option>
            {opts?.categories.map((c) => (
              <option key={c.code} value={c.code}>
                {"· ".repeat(c.level - 1)}
                {c.code} {c.name}
              </option>
            ))}
          </select>
        </label>
        <button className="underline" onClick={() => router.replace(`/dashboards?tab=${tab}`)}>
          Clear
        </button>
      </div>

      {sum && (
        <div className="mb-4 flex flex-wrap gap-6">
          <div>
            <div className="text-xs text-gray-500">Total spend</div>
            <Link className="text-lg font-semibold underline" href={lines({})}>
              {money(sum.total)}
            </Link>
          </div>
          <div>
            <div className="text-xs text-gray-500">Lines</div>
            <div className="text-lg">{sum.lines}</div>
          </div>
          <div>
            <div className="text-xs text-gray-500">Suppliers</div>
            <div className="text-lg">{sum.suppliers}</div>
          </div>
          <div>
            <div className="text-xs text-gray-500">Unclassified</div>
            <Link className="text-lg underline" href={lines({ category: "UNCLASSIFIED" })}>
              {money(sum.unclassified)}
            </Link>
          </div>
        </div>
      )}

      <nav className="mb-4 flex flex-wrap gap-4 border-b">
        {TABS.map(([k, label]) => (
          <button
            key={k}
            className={`pb-1 ${tab === k ? "border-b-2 border-black font-medium" : "text-gray-600"}`}
            onClick={() => set({ tab: k })}
          >
            {label}
          </button>
        ))}
        <a className="ml-auto pb-1 text-sm underline" href={exportHref}>
          Export CSV
        </a>
      </nav>
      {err && <p className="text-red-600">{err}</p>}
      {!err && sum?.lines === 0 && (
        <p className="text-sm text-gray-600">No spend matches these filters.</p>
      )}

      {tab === "category" && (
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left">
              <th>Category</th>
              <th />
              <th className="text-right">Spend</th>
              <th className="text-right">Share</th>
              <th className="text-right">Suppliers</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={`${r.level}-${r.code}-${r.parent_code}`}>
                <td style={{ paddingLeft: (Number(r.level) - 1) * 16 }}>
                  {r.code} {r.name}
                </td>
                <td>{Number(r.level) === 1 && <Bar value={Number(r.amount)} max={max} />}</td>
                <td className="text-right">
                  <Link className="underline" href={lines({ category: String(r.code) })}>
                    {money(Number(r.amount))}
                  </Link>
                </td>
                <td className="text-right">{pct(Number(r.share))}</td>
                <td className="text-right">{r.suppliers}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {tab === "suppliers" && (
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left">
              <th>Supplier</th>
              <th />
              <th className="text-right">Spend</th>
              <th className="text-right">Share</th>
              <th className="text-right">Categories</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={String(r.supplier_id)}>
                <td>{r.supplier_name}</td>
                <td>
                  <Bar value={Number(r.amount)} max={max} />
                </td>
                <td className="text-right">
                  <Link
                    className="underline"
                    href={lines({ supplier_id: String(r.supplier_id ?? "") })}
                  >
                    {money(Number(r.amount))}
                  </Link>
                </td>
                <td className="text-right">{pct(Number(r.share))}</td>
                <td className="text-right">{r.categories}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {tab === "count" && (
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left">
              <th>Category</th>
              <th className="text-right">Suppliers</th>
              <th className="text-right">Spend</th>
              <th className="text-right">Top supplier share</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={String(r.code)}>
                <td>
                  {r.code} {r.name}
                </td>
                <td className="text-right">{r.suppliers}</td>
                <td className="text-right">
                  <Link className="underline" href={lines({ category: String(r.code) })}>
                    {money(Number(r.amount))}
                  </Link>
                </td>
                <td className="text-right">{pct(Number(r.top_supplier_share))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {tab === "price" && (
        <div>
          {items.length === 0 ? (
            <p className="text-sm text-gray-600">
              No item has been bought in more than one month or from more than one supplier.
            </p>
          ) : (
            <>
              <label className="mb-3 block text-sm">
                Item{" "}
                <select
                  className="border p-1"
                  value={item}
                  onChange={(e) => setItem(e.target.value)}
                >
                  {items.map((i) => (
                    <option key={String(i.item_key)} value={String(i.item_key)}>
                      {i.item_key} ({i.suppliers} suppliers, {i.months} months)
                    </option>
                  ))}
                </select>
              </label>
              <PriceChart rows={rows} />
              <table className="mt-3 w-full text-sm">
                <thead>
                  <tr className="text-left">
                    <th>Month</th>
                    <th>Supplier</th>
                    <th className="text-right">Unit price</th>
                    <th className="text-right">Quantity</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, i) => (
                    <tr key={i}>
                      <td>
                        <Link
                          className="underline"
                          href={lines({
                            item_key: item,
                            month: String(r.month),
                            supplier_id: String(r.supplier_id ?? ""),
                          })}
                        >
                          {r.month}
                        </Link>
                      </td>
                      <td>{r.supplier_name}</td>
                      <td className="text-right">{money(Number(r.unit_price))}</td>
                      <td className="text-right">{r.quantity}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      )}

      {tab === "tail" && data != null && !Array.isArray(data) && (
        <div>
          <p className="mb-3 text-sm">
            {(data as Tail).tail_suppliers} of {(data as Tail).suppliers} suppliers sit beyond the
            first 80% of spend: <b>{money((data as Tail).tail_amount)}</b> (
            {pct((data as Tail).tail_share)} of total).
          </p>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left">
                <th>Supplier</th>
                <th />
                <th className="text-right">Spend</th>
                <th className="text-right">Cumulative</th>
                <th>Segment</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={String(r.supplier_id)} className={r.is_tail ? "bg-amber-50" : ""}>
                  <td>{r.supplier_name}</td>
                  <td>
                    <Bar value={Number(r.amount)} max={max} />
                  </td>
                  <td className="text-right">
                    <Link
                      className="underline"
                      href={lines({ supplier_id: String(r.supplier_id ?? "") })}
                    >
                      {money(Number(r.amount))}
                    </Link>
                  </td>
                  <td className="text-right">{pct(Number(r.cum_share))}</td>
                  <td>{r.is_tail ? "tail" : "core"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}

function PriceChart({ rows }: { rows: Row[] }) {
  const months = [...new Set(rows.map((r) => String(r.month)))].sort();
  const sups = [...new Set(rows.map((r) => String(r.supplier_name)))];
  if (months.length === 0) return null;
  const prices = rows.map((r) => Number(r.unit_price));
  const lo = Math.min(...prices);
  const hi = Math.max(...prices);
  const W = 560,
    H = 160,
    P = 28;
  const x = (m: string) =>
    P +
    (months.length === 1
      ? (W - 2 * P) / 2
      : (months.indexOf(m) / (months.length - 1)) * (W - 2 * P));
  const y = (v: number) =>
    H - P - (hi === lo ? (H - 2 * P) / 2 : ((v - lo) / (hi - lo)) * (H - 2 * P));
  const colors = ["#2563eb", "#dc2626", "#059669", "#d97706", "#7c3aed", "#0891b2"];
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="w-full max-w-xl"
      role="img"
      aria-label="Unit price by month"
    >
      <text x={2} y={y(hi) + 4} fontSize="10">
        {hi.toFixed(2)}
      </text>
      <text x={2} y={y(lo) + 4} fontSize="10">
        {lo.toFixed(2)}
      </text>
      {months.map((m) => (
        <text key={m} x={x(m)} y={H - 8} fontSize="10" textAnchor="middle">
          {m}
        </text>
      ))}
      {sups.map((s, i) => {
        const pts = rows.filter((r) => r.supplier_name === s);
        const c = colors[i % colors.length];
        return (
          <g key={s}>
            <polyline
              fill="none"
              stroke={c}
              strokeWidth="2"
              points={pts.map((r) => `${x(String(r.month))},${y(Number(r.unit_price))}`).join(" ")}
            />
            {pts.map((r) => (
              <circle
                key={String(r.month)}
                cx={x(String(r.month))}
                cy={y(Number(r.unit_price))}
                r="3"
                fill={c}
              />
            ))}
            <text x={W - P} y={14 + i * 12} fontSize="10" fill={c} textAnchor="end">
              {s}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<main className="p-8">Loading…</main>}>
      <Dashboards />
    </Suspense>
  );
}

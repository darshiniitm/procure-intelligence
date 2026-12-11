"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

type Item = {
  id: string;
  item: { description: string; supplier: string; confidence: number };
  category_code: string | null;
  category_name: string | null;
  lines: number;
};
type Category = { code: string; name: string; level: number; parent_code: string | null };

export default function Review() {
  const [items, setItems] = useState<Item[]>([]);
  const [cats, setCats] = useState<Category[]>([]);
  const [cur, setCur] = useState(0);
  const [changing, setChanging] = useState(false);
  const [query, setQuery] = useState("");
  const [msg, setMsg] = useState("");
  const [tick, setTick] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const refresh = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => {
    fetch("/api/v1/classification/review")
      .then((r) => (r.ok ? r.json() : null))
      .then((d: Item[] | null) => {
        if (d) {
          setItems(d);
          setCur((c) => Math.min(c, Math.max(0, d.length - 1)));
        }
      });
  }, [tick]);
  useEffect(() => {
    fetch("/api/v1/categories")
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setCats(d));
  }, []);

  const byCode = new Map(cats.map((c) => [c.code, c]));
  const leaves = cats.filter((c) => c.level === 3);
  const path = (c: Category) => {
    const p2 = c.parent_code ? byCode.get(c.parent_code) : undefined;
    const p1 = p2?.parent_code ? byCode.get(p2.parent_code) : undefined;
    return [p1?.name, p2?.name, c.name].filter(Boolean).join(" > ");
  };
  const matches = leaves
    .filter((c) => `${c.code} ${path(c)}`.toLowerCase().includes(query.toLowerCase()))
    .slice(0, 8);
  const item = items[cur];

  const resolve = useCallback(
    async (code: string) => {
      if (!item) return;
      const r = await fetch(`/api/v1/classification/review/${item.id}/resolve`, {
        method: "POST",
        body: JSON.stringify({ category_code: code }),
      });
      const j = await r.json().catch(() => ({}));
      setMsg(r.ok ? `Updated ${j.lines_updated} lines.` : (j.detail ?? "Failed."));
      setChanging(false);
      setQuery("");
      refresh();
    },
    [item, refresh],
  );

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (changing) {
        if (e.key === "Escape") {
          setChanging(false);
          setQuery("");
        }
        return;
      }
      if (e.key === "j" || e.key === "ArrowDown") setCur((c) => Math.min(c + 1, items.length - 1));
      else if (e.key === "k" || e.key === "ArrowUp") setCur((c) => Math.max(c - 1, 0));
      else if ((e.key === "a" || e.key === "Enter") && item?.category_code)
        void resolve(item.category_code);
      else if (e.key === "c") {
        e.preventDefault();
        setChanging(true);
        setTimeout(() => input.current?.focus(), 0);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [changing, items.length, item, resolve]);

  return (
    <main className="mx-auto max-w-3xl p-8">
      <Link href="/" className="text-sm underline">
        Home
      </Link>
      <h1 className="my-4 text-xl font-semibold">Classification review</h1>
      <p className="mb-4 text-sm text-gray-600">
        Keys: <kbd>a</kbd> or <kbd>Enter</kbd> accept, <kbd>c</kbd> change, <kbd>j</kbd>/
        <kbd>k</kbd> next/previous.
      </p>
      {msg && <p className="mb-2 text-sm">{msg}</p>}
      {items.length === 0 && <p>Nothing to review.</p>}
      <ul className="mb-4 text-sm">
        {items.map((it, i) => (
          <li key={it.id}>
            <button
              className={`w-full p-2 text-left ${i === cur ? "bg-gray-100 font-medium" : ""}`}
              onClick={() => setCur(i)}
            >
              {it.item.description}
              {it.item.supplier ? ` (${it.item.supplier})` : ""}: {it.category_name ?? "no match"} (
              {Math.round(it.item.confidence * 100)}%), {it.lines} lines
            </button>
          </li>
        ))}
      </ul>
      {item && (
        <section className="border p-4 text-sm">
          <p>
            <b>{item.item.description}</b>
            {item.item.supplier ? ` from ${item.item.supplier}` : ""}: {item.lines} lines
          </p>
          <p className="mb-3">
            Proposed:{" "}
            {item.category_code
              ? `${item.category_code} ${item.category_name} (${Math.round(item.item.confidence * 100)}%)`
              : "no usable match"}
          </p>
          {!changing ? (
            <div className="flex gap-2">
              <button
                className="border px-2 disabled:opacity-40"
                disabled={!item.category_code}
                onClick={() => item.category_code && void resolve(item.category_code)}
              >
                Accept (a)
              </button>
              <button
                className="border px-2"
                onClick={() => {
                  setChanging(true);
                  setTimeout(() => input.current?.focus(), 0);
                }}
              >
                Change (c)
              </button>
            </div>
          ) : (
            <div>
              <input
                ref={input}
                className="mb-2 w-full border p-1"
                placeholder="Type to find a category, Enter to pick the first, Esc to cancel"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && matches[0]) void resolve(matches[0].code);
                }}
              />
              <ul>
                {matches.map((c) => (
                  <li key={c.code}>
                    <button className="underline" onClick={() => void resolve(c.code)}>
                      {c.code} {path(c)}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}
    </main>
  );
}

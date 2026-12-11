"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { DataView } from "@/components/data-view";

type Run = {
  id: string;
  label: string;
  family: string;
  created_at: string;
  cases: number;
  rated: number;
  auto_pass: number;
};
type Item = {
  id: string;
  case_id: string;
  question: string;
  shape: string;
  auto_pass: boolean | null;
  error: string | null;
  score: number | null;
  verdict: string | null;
};
type Detail = {
  id: string;
  case_id: string;
  coordinates: Record<string, string>;
  request: never;
  golden: never;
  actual: never;
  auto_diff: string[];
  error: string | null;
  score: number | null;
  verdict: string | null;
  tags: string[] | null;
  note: string | null;
};
const VERDICTS = [
  ["p", "pass"],
  ["m", "partial"],
  ["f", "fail"],
] as const;

export default function Eval() {
  const router = useRouter();
  const [runs, setRuns] = useState<Run[]>([]);
  const [run, setRun] = useState("");
  const [items, setItems] = useState<Item[]>([]);
  const [unrated, setUnrated] = useState(false);
  const [sel, setSel] = useState<string | null>(null);
  const [d, setD] = useState<Detail | null>(null);
  const [tags, setTags] = useState<string[]>([]);
  const [allTags, setAllTags] = useState<string[]>([]);
  const [score, setScore] = useState<number | null>(null);
  const [verdict, setVerdict] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState("");
  const noteRef = useRef<HTMLTextAreaElement>(null);

  const loadRuns = useCallback(() => {
    fetch("/api/v1/eval/runs").then(async (r) => {
      if (r.status === 401) return router.push("/login");
      if (!r.ok) return setMsg((await r.json()).detail ?? "Admins only");
      const rs: Run[] = await r.json();
      setRuns(rs);
      setRun((cur) => cur || rs[0]?.id || "");
    });
    fetch("/api/v1/eval/tags")
      .then((r) => (r.ok ? r.json() : []))
      .then(setAllTags);
  }, [router]);
  useEffect(loadRuns, [loadRuns]);

  const loadItems = useCallback(() => {
    if (!run) return;
    fetch(`/api/v1/eval/runs/${run}/results${unrated ? "?unrated=true" : ""}`)
      .then((r) => (r.ok ? r.json() : []))
      .then((rows: Item[]) => {
        setItems(rows);
        setSel((cur) => cur ?? rows[0]?.id ?? null);
      });
  }, [run, unrated]);
  useEffect(loadItems, [loadItems]);

  useEffect(() => {
    if (!sel) return;
    fetch(`/api/v1/eval/results/${sel}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((x: Detail | null) => {
        if (!x) return;
        setD(x);
        setScore(x.score);
        setVerdict(x.verdict);
        setTags(x.tags ?? []);
        setNote(x.note ?? "");
        setMsg("");
      });
  }, [sel]);

  const move = useCallback(
    (by: number) => {
      const i = items.findIndex((x) => x.id === sel);
      const next = items[Math.min(items.length - 1, Math.max(0, i + by))];
      if (next) setSel(next.id);
    },
    [items, sel],
  );

  const save = useCallback(async () => {
    if (!d || score === null || !verdict) return setMsg("Pick a score (0-5) and a verdict first");
    const r = await fetch(`/api/v1/eval/results/${d.id}/rating`, {
      method: "PUT",
      body: JSON.stringify({ score, verdict, tags: score === 5 ? [] : tags, note }),
    });
    if (!r.ok) {
      const detail = await r.json().catch(() => null);
      return setMsg(detail?.detail ?? `Could not save (HTTP ${r.status})`);
    }
    setMsg("Saved");
    setItems((xs) => xs.map((x) => (x.id === d.id ? { ...x, score, verdict } : x)));
    loadRuns();
    move(1);
  }, [d, score, verdict, tags, note, loadRuns, move]);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const t = e.target as HTMLElement;
      if (t.tagName === "TEXTAREA" || t.tagName === "INPUT" || t.tagName === "SELECT") return;
      if (/^[0-5]$/.test(e.key)) setScore(Number(e.key));
      else if (e.key === "p") setVerdict("pass");
      else if (e.key === "m") setVerdict("partial");
      else if (e.key === "f") setVerdict("fail");
      else if (e.key === "n") {
        e.preventDefault();
        noteRef.current?.focus();
      } else if (e.key === "j") move(1);
      else if (e.key === "k") move(-1);
      else if (e.key === "Enter") void save();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [move, save]);

  const cur = runs.find((r) => r.id === run);
  return (
    <main className="mx-auto max-w-7xl p-6">
      <div className="mb-3 flex flex-wrap items-center gap-4 text-sm">
        <Link href="/" className="underline">
          Home
        </Link>
        <h1 className="text-lg font-semibold">Rate results</h1>
        <select
          className="border p-1"
          value={run}
          onChange={(e) => {
            setRun(e.target.value);
            setSel(null);
          }}
        >
          {runs.map((r) => (
            <option key={r.id} value={r.id}>
              {r.family} · {r.label} · {r.created_at.slice(0, 16)} ({r.rated}/{r.cases} rated)
            </option>
          ))}
        </select>
        <label>
          <input
            type="checkbox"
            checked={unrated}
            onChange={(e) => {
              setUnrated(e.target.checked);
              setSel(null);
            }}
          />{" "}
          unrated only
        </label>
        {run && (
          <Link className="underline" href={`/eval/report?run=${run}`}>
            Report
          </Link>
        )}
        {run && (
          <a className="underline" href={`/api/v1/eval/runs/${run}/export`}>
            Export ratings
          </a>
        )}
        <span className="text-gray-500">
          keys: 0-5 score · p/m/f verdict · n note · Enter save and next · j/k move
        </span>
      </div>
      {msg && <p className="mb-2 text-sm">{msg}</p>}
      {cur && (
        <p className="mb-2 text-xs text-gray-600">
          The automatic check agrees with the golden on {cur.auto_pass} of {cur.cases} cases. It is
          a hint; your rating is the verdict.
        </p>
      )}
      <div className="flex gap-4">
        <ul className="h-[80vh] w-64 shrink-0 overflow-y-auto border text-xs">
          {items.map((x) => (
            <li key={x.id}>
              <button
                className={`block w-full px-2 py-1 text-left ${x.id === sel ? "bg-blue-50" : ""}`}
                onClick={() => setSel(x.id)}
              >
                <b>{x.case_id}</b> {x.question} · {x.shape}
                <span className="float-right">
                  {x.score !== null ? `${x.score} ${x.verdict}` : ""}
                  {x.auto_pass === false ? " ⚑" : ""}
                </span>
              </button>
            </li>
          ))}
        </ul>
        {d && (
          <section className="min-w-0 flex-1 space-y-3">
            <div className="flex flex-wrap gap-1 text-xs">
              {Object.entries(d.coordinates)
                .filter(([, v]) => v !== "n/a")
                .map(([k, v]) => (
                  <span key={k} className="rounded bg-gray-100 px-1">
                    {k}: {v}
                  </span>
                ))}
            </div>
            <div>
              <h2 className="text-sm font-medium">Input (what was asked, on which planted data)</h2>
              <DataView value={d.request} />
            </div>
            {(d.auto_diff.length > 0 || d.error) && (
              <div className="border border-amber-400 bg-amber-50 p-2 text-xs">
                <b>Automatic check found differences (hint):</b>
                <ul className="list-disc pl-5">
                  {d.auto_diff.map((x, i) => (
                    <li key={i}>{x}</li>
                  ))}
                  {d.error && <li>{d.error}</li>}
                </ul>
              </div>
            )}
            <div className="grid grid-cols-2 gap-4">
              <div>
                <h2 className="text-sm font-medium">Golden (true answer)</h2>
                <DataView value={d.golden} />
              </div>
              <div>
                <h2 className="text-sm font-medium">System output</h2>
                <DataView value={d.actual} />
              </div>
            </div>
            <div className="border-t pt-3 text-sm">
              <div className="mb-2 flex flex-wrap items-center gap-2">
                Score
                {[0, 1, 2, 3, 4, 5].map((s) => (
                  <button
                    key={s}
                    className={`h-7 w-7 border ${score === s ? "bg-black text-white" : ""}`}
                    onClick={() => setScore(s)}
                  >
                    {s}
                  </button>
                ))}
                <span className="ml-4">Verdict</span>
                {VERDICTS.map(([k, v]) => (
                  <button
                    key={v}
                    className={`border px-2 ${verdict === v ? "bg-black text-white" : ""}`}
                    onClick={() => setVerdict(v)}
                  >
                    {v} ({k})
                  </button>
                ))}
              </div>
              {score !== 5 && (
                <div className="mb-2 flex flex-wrap gap-2 text-xs">
                  {allTags.map((t) => (
                    <label key={t}>
                      <input
                        type="checkbox"
                        checked={tags.includes(t)}
                        onChange={(e) =>
                          setTags(e.target.checked ? [...tags, t] : tags.filter((x) => x !== t))
                        }
                      />{" "}
                      {t}
                    </label>
                  ))}
                </div>
              )}
              <textarea
                ref={noteRef}
                className="mb-2 w-full border p-1 text-sm"
                rows={2}
                placeholder="Why? One sentence, especially for 3 or below"
                value={note}
                onChange={(e) => setNote(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Escape") (e.target as HTMLElement).blur();
                }}
              />
              <button className="bg-black px-3 py-1 text-white" onClick={() => void save()}>
                Save and next
              </button>
            </div>
          </section>
        )}
      </div>
    </main>
  );
}

"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { authClient } from "@/lib/auth-client";

type Member = { id: string; email: string; name: string; role: string };
type Me = { user_id: string; tenant_id: string; role: string };

export default function Home() {
  const [me, setMe] = useState<Me | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [msg, setMsg] = useState("");

  const [tick, setTick] = useState(0);
  const router = useRouter();

  useEffect(() => {
    fetch("/api/v1/me")
      .then(async (r) => {
        if (r.status === 401) return router.push("/login");
        setMe(await r.json());
        setMembers(await (await fetch("/api/v1/members")).json());
      })
      .catch(() => setMsg("Could not reach the server"));
  }, [tick, router]);

  async function invite(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    const r = await fetch("/api/v1/invites", {
      method: "POST",
      body: JSON.stringify({ email: f.get("email"), role: f.get("role") }),
    });
    setMsg(r.ok ? "Invite created. Ask them to sign up with that email." : (await r.json()).detail);
    if (r.ok) {
      form.reset();
      setTick((t) => t + 1);
    }
  }

  if (!me) return <main className="p-8">Loading…</main>;
  return (
    <main className="mx-auto max-w-2xl p-8">
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-xl font-semibold">Procure Intelligence</h1>
        <button
          className="underline"
          onClick={async () => {
            await authClient.signOut();
            router.push("/login");
          }}
        >
          Sign out
        </button>
      </div>
      <p className="mb-4 text-sm text-gray-600">Your role: {me.role}</p>
      {me.role === "admin" && (
        <a href="/eval" className="mb-4 block underline">
          Rate evaluation results
        </a>
      )}
      <a href="/dashboards" className="mb-4 block underline">
        Spend dashboards
      </a>
      <a href="/uploads" className="mb-4 block underline">
        Spend files
      </a>
      <a href="/suppliers" className="mb-4 block underline">
        Suppliers
      </a>
      <a href="/review" className="mb-4 block underline">
        Classification review
      </a>
      <h2 className="mb-2 font-medium">Members</h2>
      <ul className="mb-6">
        {members.map((m) => (
          <li key={m.id}>
            {m.name} ({m.email}), {m.role}
          </li>
        ))}
      </ul>
      {me.role === "admin" && (
        <form onSubmit={invite} className="flex gap-2">
          <input
            name="email"
            type="email"
            placeholder="Invite email"
            required
            className="border p-2"
          />
          <select name="role" className="border p-2" defaultValue="buyer">
            <option>admin</option>
            <option>buyer</option>
            <option>viewer</option>
          </select>
          <button className="bg-black p-2 text-white">Invite</button>
        </form>
      )}
      {msg && <p className="mt-2 text-sm">{msg}</p>}
    </main>
  );
}

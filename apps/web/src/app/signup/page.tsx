"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { authClient } from "@/lib/auth-client";

export default function Signup() {
  const [error, setError] = useState("");
  const router = useRouter();
  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const { error } = await authClient.signUp.email({
      name: String(f.get("name")),
      email: String(f.get("email")),
      password: String(f.get("password")),
    });
    if (error) setError(error.message ?? "Sign up failed");
    else router.push("/");
  }
  return (
    <main className="mx-auto max-w-sm p-8">
      <h1 className="mb-4 text-xl font-semibold">Create account</h1>
      <p className="mb-4 text-sm text-gray-600">
        If your admin invited this email address, you will join their workspace.
      </p>
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        <input name="name" placeholder="Name" required className="border p-2" />
        <input name="email" type="email" placeholder="Email" required className="border p-2" />
        <input
          name="password"
          type="password"
          minLength={10}
          placeholder="Password (10+ chars)"
          required
          className="border p-2"
        />
        <button className="bg-black p-2 text-white">Sign up</button>
        {error && <p className="text-red-600">{error}</p>}
      </form>
    </main>
  );
}

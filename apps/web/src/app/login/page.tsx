"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { authClient } from "@/lib/auth-client";

export default function Login() {
  const [error, setError] = useState("");
  const router = useRouter();
  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const { error } = await authClient.signIn.email({
      email: String(f.get("email")),
      password: String(f.get("password")),
    });
    if (error) setError(error.message ?? "Sign in failed");
    else router.push("/");
  }
  return (
    <main className="mx-auto max-w-sm p-8">
      <h1 className="mb-4 text-xl font-semibold">Sign in</h1>
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        <input name="email" type="email" placeholder="Email" required className="border p-2" />
        <input
          name="password"
          type="password"
          placeholder="Password"
          required
          className="border p-2"
        />
        <button className="bg-black p-2 text-white">Sign in</button>
        {error && <p className="text-red-600">{error}</p>}
      </form>
      <p className="mt-4 text-sm">
        No account?{" "}
        <a className="underline" href="/signup">
          Sign up
        </a>
      </p>
    </main>
  );
}

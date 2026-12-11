import { apiTokenFor } from "@/lib/token";

const API = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

async function proxy(req: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const token = await apiTokenFor(req.headers);
  if (!token) return Response.json({ detail: "not signed in" }, { status: 401 });
  const { path } = await params;
  const hasBody = req.method !== "GET" && req.method !== "HEAD";
  const res = await fetch(`${API}/${path.join("/")}`, {
    method: req.method,
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: hasBody ? await req.text() : undefined,
  });
  return new Response(await res.text(), {
    status: res.status,
    headers: { "Content-Type": "application/json" },
  });
}

export { proxy as GET, proxy as POST, proxy as PUT, proxy as PATCH, proxy as DELETE };

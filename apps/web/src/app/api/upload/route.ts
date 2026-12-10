import { apiTokenFor } from "@/lib/token";

const API = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

// Streams the multipart body straight through to the API (files can be up to 50 MB).
export async function POST(req: Request) {
  const token = await apiTokenFor(req.headers);
  if (!token) return Response.json({ detail: "not signed in" }, { status: 401 });
  const res = await fetch(`${API}/files`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": req.headers.get("content-type") ?? "",
    },
    body: req.body,
    // @ts-expect-error duplex is required by Node's fetch for streaming bodies
    duplex: "half",
  });
  return new Response(await res.text(), {
    status: res.status,
    headers: { "Content-Type": "application/json" },
  });
}

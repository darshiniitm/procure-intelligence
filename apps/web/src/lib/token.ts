import { SignJWT } from "jose";
import { auth, pool } from "@/lib/auth";

/** Short-lived JWT for the API, minted server-side only. The browser never sees it. */
export async function apiTokenFor(headers: Headers): Promise<string | null> {
  const session = await auth.api.getSession({ headers });
  if (!session) return null;
  const { rows } = await pool.query("SELECT * FROM my_membership($1)", [session.user.id]);
  if (rows.length === 0) return null;
  const secret = process.env.AUTH_JWT_SECRET;
  if (!secret) throw new Error("AUTH_JWT_SECRET is not set");
  return new SignJWT({ tenant_id: rows[0].tenant_id })
    .setProtectedHeader({ alg: "HS256" })
    .setSubject(session.user.id)
    .setExpirationTime("5m")
    .sign(new TextEncoder().encode(secret));
}

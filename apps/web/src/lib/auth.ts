import { betterAuth } from "better-auth";
import { nextCookies } from "better-auth/next-js";
import { Pool } from "pg";

// Connects as the non-owner `procure_app` role, so row-level security applies.
export const pool = new Pool({ connectionString: process.env.WEB_DATABASE_URL });

export const auth = betterAuth({
  database: pool,
  secret: process.env.AUTH_SECRET,
  baseURL: process.env.BETTER_AUTH_URL,
  emailAndPassword: { enabled: true, minPasswordLength: 10, autoSignIn: true },
  databaseHooks: {
    user: {
      create: {
        // Joins the tenant the user was invited to, or creates a new workspace (admin).
        after: async (user) => {
          await pool.query("SELECT * FROM claim_signup($1, $2, $3)", [
            user.id,
            user.email,
            user.name,
          ]);
        },
      },
    },
  },
  plugins: [nextCookies()],
});

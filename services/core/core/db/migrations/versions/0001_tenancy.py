"""tenants, auth tables, membership, invitations, audit, RLS

The app role (procure_app) is NOT the table owner and not a superuser, so RLS applies to it.
Its password is set from the APP_DB_PASSWORD env var by the migration runner.
"""

import os

from alembic import op

revision = "0001"
down_revision = None

TENANT_TABLES = ["membership", "invitation", "audit_event"]


def upgrade() -> None:
    pw = os.environ.get("APP_DB_PASSWORD", "procure_app")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute(
        f"""
        DO $$ BEGIN
          IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'procure_app') THEN
            CREATE ROLE procure_app LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{pw.replace("'", "''")}';
          ELSE
            ALTER ROLE procure_app PASSWORD '{pw.replace("'", "''")}';
          END IF;
        END $$;
        """
    )

    op.execute(
        """
        CREATE TABLE worker_heartbeat (
            worker_id text PRIMARY KEY,
            beat_at timestamptz NOT NULL
        );
        CREATE TABLE tenant (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            name text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );

        -- Better Auth tables (its default schema). Not tenant-scoped.
        CREATE TABLE "user" (
            id text PRIMARY KEY,
            name text NOT NULL,
            email text NOT NULL UNIQUE,
            "emailVerified" boolean NOT NULL DEFAULT false,
            image text,
            "createdAt" timestamptz NOT NULL DEFAULT now(),
            "updatedAt" timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE session (
            id text PRIMARY KEY,
            "expiresAt" timestamptz NOT NULL,
            token text NOT NULL UNIQUE,
            "createdAt" timestamptz NOT NULL DEFAULT now(),
            "updatedAt" timestamptz NOT NULL DEFAULT now(),
            "ipAddress" text,
            "userAgent" text,
            "userId" text NOT NULL REFERENCES "user"(id) ON DELETE CASCADE
        );
        CREATE TABLE account (
            id text PRIMARY KEY,
            "accountId" text NOT NULL,
            "providerId" text NOT NULL,
            "userId" text NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
            "accessToken" text,
            "refreshToken" text,
            "idToken" text,
            "accessTokenExpiresAt" timestamptz,
            "refreshTokenExpiresAt" timestamptz,
            scope text,
            password text,
            "createdAt" timestamptz NOT NULL DEFAULT now(),
            "updatedAt" timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE verification (
            id text PRIMARY KEY,
            identifier text NOT NULL,
            value text NOT NULL,
            "expiresAt" timestamptz NOT NULL,
            "createdAt" timestamptz NOT NULL DEFAULT now(),
            "updatedAt" timestamptz NOT NULL DEFAULT now()
        );

        CREATE TABLE membership (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            user_id text NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
            role text NOT NULL CHECK (role IN ('admin', 'buyer', 'viewer')),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (user_id)
        );
        CREATE TABLE invitation (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            email text NOT NULL,
            role text NOT NULL CHECK (role IN ('admin', 'buyer', 'viewer')),
            status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted')),
            invited_by text,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE UNIQUE INDEX invitation_pending_email
            ON invitation (lower(email)) WHERE status = 'pending';
        CREATE TABLE audit_event (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            actor_type text NOT NULL CHECK (actor_type IN ('user', 'agent')),
            actor_id text NOT NULL,
            action text NOT NULL,
            target_type text,
            target_id text,
            detail_json jsonb NOT NULL DEFAULT '{}',
            created_at timestamptz NOT NULL DEFAULT now()
        );
        """
    )

    for t in TENANT_TABLES:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON {t}
            USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
            """
        )
    # Audit events are append-only for the app role.
    op.execute("REVOKE UPDATE, DELETE ON audit_event FROM PUBLIC")

    # Signup flow: runs before any tenant context exists, so it is a SECURITY DEFINER function.
    op.execute(
        """
        CREATE FUNCTION claim_signup(p_user_id text, p_email text, p_name text)
        RETURNS TABLE (tenant_id uuid, role text)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
        DECLARE inv invitation%ROWTYPE; t uuid;
        BEGIN
          SELECT * INTO inv FROM invitation
            WHERE lower(email) = lower(p_email) AND status = 'pending' FOR UPDATE;
          IF FOUND THEN
            INSERT INTO membership (tenant_id, user_id, role) VALUES (inv.tenant_id, p_user_id, inv.role);
            UPDATE invitation SET status = 'accepted' WHERE id = inv.id;
            INSERT INTO audit_event (tenant_id, actor_type, actor_id, action, target_type, target_id,
                                     detail_json)
              VALUES (inv.tenant_id, 'user', p_user_id, 'invite.accepted', 'user', p_user_id,
                      jsonb_build_object('role', inv.role));
            RETURN QUERY SELECT inv.tenant_id, inv.role;
          ELSE
            INSERT INTO tenant (name) VALUES (coalesce(nullif(p_name, ''), p_email) || '''s workspace')
              RETURNING id INTO t;
            INSERT INTO membership (tenant_id, user_id, role) VALUES (t, p_user_id, 'admin');
            INSERT INTO audit_event (tenant_id, actor_type, actor_id, action, target_type, target_id)
              VALUES (t, 'user', p_user_id, 'tenant.created', 'tenant', t::text);
            RETURN QUERY SELECT t, 'admin'::text;
          END IF;
        END $$;

        CREATE FUNCTION my_membership(p_user_id text)
        RETURNS TABLE (tenant_id uuid, role text)
        LANGUAGE sql SECURITY DEFINER SET search_path = public AS $$
          SELECT m.tenant_id, m.role FROM membership m WHERE m.user_id = p_user_id
        $$;
        REVOKE ALL ON FUNCTION claim_signup(text, text, text), my_membership(text) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION claim_signup(text, text, text), my_membership(text)
          TO procure_app;
        """
    )

    op.execute(
        """
        GRANT SELECT, INSERT, UPDATE, DELETE ON "user", session, account, verification,
              worker_heartbeat TO procure_app;
        GRANT SELECT ON tenant TO procure_app;
        GRANT SELECT, INSERT, UPDATE, DELETE ON membership, invitation TO procure_app;
        GRANT SELECT, INSERT ON audit_event TO procure_app;
        """
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only")

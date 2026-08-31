-- Durable session and refresh-token state.
-- The JWT remains the transport format, but PostgreSQL is the source of truth
-- for refresh-token rotation and revocation.
CREATE TABLE auth_sessions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    last_seen_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    revoke_reason varchar(64),
    user_agent varchar(500),
    ip_address varchar(45),
    CONSTRAINT ck_auth_sessions_expiry_after_creation CHECK (expires_at > created_at)
);

CREATE INDEX ix_auth_sessions_user_id ON auth_sessions(user_id);
CREATE INDEX ix_auth_sessions_active_user
    ON auth_sessions(user_id, expires_at)
    WHERE revoked_at IS NULL;

CREATE TABLE auth_refresh_tokens (
    jti uuid PRIMARY KEY,
    session_id uuid NOT NULL REFERENCES auth_sessions(id) ON DELETE CASCADE,
    token_hash varchar(128) NOT NULL,
    issued_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    used_at timestamptz,
    revoked_at timestamptz,
    CONSTRAINT ck_auth_refresh_tokens_expiry_after_issue CHECK (expires_at > issued_at)
);

CREATE INDEX ix_auth_refresh_tokens_session_id
    ON auth_refresh_tokens(session_id, issued_at DESC);
CREATE INDEX ix_auth_refresh_tokens_expiry
    ON auth_refresh_tokens(expires_at);

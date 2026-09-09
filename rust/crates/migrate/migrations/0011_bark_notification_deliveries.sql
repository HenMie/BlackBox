CREATE TABLE bark_notification_deliveries (
    id uuid PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    character_id uuid NOT NULL REFERENCES ai_characters(id) ON DELETE CASCADE,
    task_id uuid NOT NULL REFERENCES async_jobs(id) ON DELETE CASCADE,
    result_id uuid NOT NULL,
    kind text NOT NULL CHECK (kind IN ('diary', 'moment', 'moment_reply')),
    title text NOT NULL,
    body text NOT NULL,
    status text NOT NULL CHECK (status IN ('disabled', 'pending', 'processing', 'sent', 'failed', 'uncertain')),
    phase text NOT NULL DEFAULT 'preparing' CHECK (phase IN ('preparing', 'sending')),
    lease_token uuid,
    lease_until timestamptz,
    attempts integer NOT NULL DEFAULT 0,
    error_code text,
    error_message text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (task_id)
);

CREATE INDEX bark_notification_deliveries_pending_idx
    ON bark_notification_deliveries (status, updated_at)
    WHERE status IN ('pending', 'processing');

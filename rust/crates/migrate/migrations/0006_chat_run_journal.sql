-- Durable execution state for a single idempotent chat run. Transport loss does
-- not end execution; an abandoned database session identifies an interrupted run.
CREATE TABLE chat_run_records (
    user_id UUID NOT NULL,
    operation VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(255) NOT NULL,
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    user_message_id UUID NOT NULL REFERENCES chat_messages(id) ON DELETE CASCADE,
    assistant_message_id UUID NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'completed', 'error', 'interrupted', 'cancelled')),
    cancel_requested BOOLEAN NOT NULL DEFAULT FALSE,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    usage JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, operation, idempotency_key),
    FOREIGN KEY (user_id, operation, idempotency_key)
        REFERENCES idempotency_records(user_id, operation, idempotency_key) ON DELETE CASCADE
);

CREATE TABLE chat_run_events (
    user_id UUID NOT NULL,
    operation VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(255) NOT NULL,
    event_id BIGINT NOT NULL CHECK (event_id > 0),
    frame TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, operation, idempotency_key, event_id),
    FOREIGN KEY (user_id, operation, idempotency_key)
        REFERENCES chat_run_records(user_id, operation, idempotency_key) ON DELETE CASCADE
);

CREATE INDEX ix_chat_run_records_conversation ON chat_run_records(conversation_id);
CREATE INDEX ix_chat_run_records_running ON chat_run_records(status) WHERE status = 'running';

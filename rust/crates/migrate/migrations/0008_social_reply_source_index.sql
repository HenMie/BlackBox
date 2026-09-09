-- Each comment has one durable reply task; read paths join by this source.
CREATE UNIQUE INDEX ix_social_generation_reply_source
    ON social_generation_tasks(source_interaction_id)
    WHERE source_interaction_id IS NOT NULL;

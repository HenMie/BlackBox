#[derive(Clone, Copy)]
enum ConversationScope {
    ActiveOnly,
    AllOwned,
}

fn character_effective_active_messages_cte(scope: ConversationScope) -> String {
    let conversation_status_filter = match scope {
        ConversationScope::ActiveOnly => "AND conversations.status = 'active' ",
        ConversationScope::AllOwned => "",
    };
    format!(
        "WITH RECURSIVE effective_active_messages(id, parent_id, conversation_id) AS ( \
       SELECT head.id, head.parent_id, head.conversation_id \
       FROM conversations \
       JOIN chat_messages head ON head.id = conversations.active_message_id \
       WHERE conversations.user_id = $1 \
         AND conversations.character_id = $2 \
         {conversation_status_filter}\
         AND head.deleted_at IS NULL \
       UNION ALL \
       SELECT parent.id, parent.parent_id, parent.conversation_id \
       FROM chat_messages parent \
       JOIN effective_active_messages child \
         ON child.parent_id = parent.id \
        AND child.conversation_id = parent.conversation_id \
       WHERE parent.deleted_at IS NULL \
     ) "
    )
}

fn active_conversation_effective_messages_cte() -> String {
    character_effective_active_messages_cte(ConversationScope::ActiveOnly)
}

pub(crate) fn all_owned_conversation_effective_messages_cte() -> String {
    character_effective_active_messages_cte(ConversationScope::AllOwned)
}

pub(crate) fn memory_rebuild_conversation_messages_query() -> String {
    let effective_messages_cte = active_conversation_effective_messages_cte();
    format!(
        "{effective_messages_cte}\
         SELECT messages.id, messages.conversation_id, messages.role, \
                COALESCE((SELECT string_agg(part->>'text', '' ORDER BY ordinal) \
                          FROM jsonb_array_elements(messages.parts) WITH ORDINALITY AS item(part, ordinal) \
                          WHERE part->>'type' = 'text'), '') AS content, \
                messages.created_at \
         FROM chat_messages messages \
         JOIN effective_active_messages active \
           ON messages.id = active.id \
          AND messages.conversation_id = active.conversation_id \
         JOIN conversations ON messages.conversation_id = conversations.id \
         ORDER BY conversations.created_at, messages.created_at"
    )
}

pub(crate) fn memory_rebuild_flat_messages_query() -> String {
    let effective_messages_cte = active_conversation_effective_messages_cte();
    format!(
        "{effective_messages_cte}\
         SELECT messages.id, messages.conversation_id, messages.role, \
                COALESCE((SELECT string_agg(part->>'text', '' ORDER BY ordinal) \
                          FROM jsonb_array_elements(messages.parts) WITH ORDINALITY AS item(part, ordinal) \
                          WHERE part->>'type' = 'text'), '') AS content, \
                messages.created_at \
         FROM chat_messages messages \
         JOIN effective_active_messages active \
           ON messages.id = active.id \
          AND messages.conversation_id = active.conversation_id \
         ORDER BY messages.created_at, messages.id"
    )
}

pub(crate) fn memory_rebuild_message_count_query() -> String {
    let effective_messages_cte = active_conversation_effective_messages_cte();
    format!(
        "{effective_messages_cte}\
         SELECT COUNT(id) FROM effective_active_messages"
    )
}

const TABLE_FILL_EFFECTIVE_MESSAGES_CTE: &str = "WITH RECURSIVE effective_active_messages(id, parent_id, conversation_id) AS ( \
       SELECT head.id, head.parent_id, head.conversation_id \
       FROM conversations \
       JOIN chat_messages head ON head.id = conversations.active_message_id \
       WHERE conversations.id = $1 \
         AND conversations.user_id = $2 \
         AND head.deleted_at IS NULL \
       UNION ALL \
       SELECT parent.id, parent.parent_id, parent.conversation_id \
       FROM chat_messages parent \
       JOIN effective_active_messages child \
         ON child.parent_id = parent.id \
        AND child.conversation_id = parent.conversation_id \
       WHERE parent.conversation_id = $1 \
         AND parent.deleted_at IS NULL \
     ) ";

pub(crate) fn table_fill_conversation_messages_query() -> String {
    format!(
        "{TABLE_FILL_EFFECTIVE_MESSAGES_CTE}\
         SELECT messages.role, \
                COALESCE((SELECT string_agg(part->>'text', '' ORDER BY ordinal) \
                          FROM jsonb_array_elements(messages.parts) WITH ORDINALITY AS item(part, ordinal) \
                          WHERE part->>'type' = 'text'), '') AS content \
         FROM chat_messages messages \
         JOIN effective_active_messages active \
           ON messages.id = active.id \
          AND messages.conversation_id = active.conversation_id \
         ORDER BY messages.created_at DESC \
         LIMIT $3"
    )
}

pub(crate) fn table_fill_conversation_message_count_query() -> String {
    format!(
        "{TABLE_FILL_EFFECTIVE_MESSAGES_CTE}\
         SELECT COUNT(*)::bigint \
         FROM chat_messages messages \
         JOIN effective_active_messages active \
           ON messages.id = active.id \
          AND messages.conversation_id = active.conversation_id"
    )
}

pub(crate) fn table_fill_conversation_messages_since_query() -> String {
    format!(
        "{} WHERE messages.created_at > $3",
        table_fill_conversation_message_count_query()
    )
}

pub(crate) fn table_fill_chat_summary_source_messages_query() -> String {
    format!(
        "{TABLE_FILL_EFFECTIVE_MESSAGES_CTE}\
         SELECT messages.id, messages.conversation_id, messages.created_at \
         FROM chat_messages messages \
         JOIN effective_active_messages active \
           ON messages.id = active.id \
          AND messages.conversation_id = active.conversation_id \
         JOIN conversations ON messages.conversation_id = conversations.id \
         WHERE messages.id = ANY($3) \
           AND conversations.character_id = $4 \
         ORDER BY messages.created_at, messages.id"
    )
}

pub(crate) fn memory_writeback_source_messages_query() -> String {
    format!(
        "{TABLE_FILL_EFFECTIVE_MESSAGES_CTE}\
         SELECT messages.id, messages.role, \
                COALESCE((SELECT string_agg(part->>'text', '' ORDER BY ordinal) \
                          FROM jsonb_array_elements(messages.parts) WITH ORDINALITY AS item(part, ordinal) \
                          WHERE part->>'type' = 'text'), '') AS content, \
                messages.created_at \
         FROM chat_messages messages \
         JOIN effective_active_messages active \
           ON messages.id = active.id \
          AND messages.conversation_id = active.conversation_id \
         JOIN conversations ON messages.conversation_id = conversations.id \
         WHERE messages.id = ANY($3) \
           AND conversations.character_id = $4 \
           AND messages.role IN ('user', 'assistant') \
         ORDER BY messages.created_at, messages.id"
    )
}

pub(crate) fn table_fill_chat_summary_position_query() -> String {
    format!(
        "{TABLE_FILL_EFFECTIVE_MESSAGES_CTE}\
         SELECT COUNT(*)::bigint \
         FROM chat_messages messages \
         JOIN effective_active_messages active \
           ON messages.id = active.id \
          AND messages.conversation_id = active.conversation_id \
         WHERE (messages.created_at, messages.id) <= ($3, $4)"
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rebuild_queries_share_scoped_effective_active_chain() {
        for query in [
            memory_rebuild_conversation_messages_query(),
            memory_rebuild_flat_messages_query(),
            memory_rebuild_message_count_query(),
        ] {
            assert!(query.contains("WITH RECURSIVE effective_active_messages"));
            assert!(query.contains("conversations.user_id = $1"));
            assert!(query.contains("conversations.character_id = $2"));
            assert!(query.contains("conversations.status = 'active'"));
            assert!(query.contains("root.parent_id IS NULL"));
            assert!(query.contains("root.is_active = TRUE"));
            assert!(query.contains("root.is_deleted = FALSE"));
            assert!(query.contains("child.parent_id = parent.id"));
            assert!(query.contains("child.conversation_id = parent.conversation_id"));
            assert!(query.contains("child.is_active = TRUE"));
            assert!(query.contains("child.is_deleted = FALSE"));
        }
    }

    #[test]
    fn rebuild_message_reads_join_the_effective_chain() {
        for query in [
            memory_rebuild_conversation_messages_query(),
            memory_rebuild_flat_messages_query(),
        ] {
            assert!(query.contains("JOIN effective_active_messages active"));
            assert!(query.contains("messages.id = active.id"));
            assert!(query.contains("messages.conversation_id = active.conversation_id"));
        }

        assert!(
            memory_rebuild_conversation_messages_query()
                .contains("ORDER BY conversations.created_at, messages.created_at")
        );
        assert!(
            memory_rebuild_flat_messages_query()
                .contains("ORDER BY messages.created_at, messages.id")
        );
        assert!(
            memory_rebuild_message_count_query()
                .contains("SELECT COUNT(id) FROM effective_active_messages")
        );
    }

    #[test]
    fn all_owned_conversation_cte_is_status_neutral() {
        let query = all_owned_conversation_effective_messages_cte();

        assert!(query.contains("WITH RECURSIVE effective_active_messages"));
        assert!(query.contains("conversations.user_id = $1"));
        assert!(query.contains("conversations.character_id = $2"));
        assert!(!query.contains("conversations.status"));
        assert!(query.contains("root.parent_id IS NULL"));
        assert!(query.contains("root.is_active = TRUE"));
        assert!(query.contains("root.is_deleted = FALSE"));
        assert!(query.contains("child.parent_id = parent.id"));
        assert!(query.contains("child.conversation_id = parent.conversation_id"));
        assert!(query.contains("child.is_active = TRUE"));
        assert!(query.contains("child.is_deleted = FALSE"));
    }

    #[test]
    fn table_fill_context_reads_recent_effective_conversation_chain() {
        let query = table_fill_conversation_messages_query();

        assert!(query.contains("WITH RECURSIVE effective_active_messages"));
        assert!(query.contains("root.conversation_id = $1"));
        assert!(query.contains("conversations.user_id = $2"));
        assert!(!query.contains("conversations.status"));
        assert!(query.contains("root.parent_id IS NULL"));
        assert!(query.contains("root.is_active = TRUE"));
        assert!(query.contains("root.is_deleted = FALSE"));
        assert!(query.contains("child.parent_id = parent.id"));
        assert!(query.contains("child.conversation_id = parent.conversation_id"));
        assert!(query.contains("child.conversation_id = $1"));
        assert!(query.contains("child.is_active = TRUE"));
        assert!(query.contains("child.is_deleted = FALSE"));
        assert!(query.contains("JOIN effective_active_messages active"));
        assert!(query.contains("messages.id = active.id"));
        assert!(query.contains("messages.conversation_id = active.conversation_id"));
        assert!(query.contains("ORDER BY messages.created_at DESC"));
        assert!(query.contains("LIMIT $3"));
    }

    #[test]
    fn memory_writeback_sources_use_one_owned_effective_conversation_chain() {
        let query = memory_writeback_source_messages_query();

        assert!(query.contains("WITH RECURSIVE effective_active_messages"));
        assert!(query.contains("root.conversation_id = $1"));
        assert!(query.contains("conversations.user_id = $2"));
        assert!(query.contains("conversations.character_id = $4"));
        assert!(!query.contains("conversations.status"));
        assert!(query.contains("root.parent_id IS NULL"));
        assert!(query.contains("root.is_active = TRUE"));
        assert!(query.contains("root.is_deleted = FALSE"));
        assert!(query.contains("child.parent_id = parent.id"));
        assert!(query.contains("child.conversation_id = parent.conversation_id"));
        assert!(query.contains("child.is_active = TRUE"));
        assert!(query.contains("child.is_deleted = FALSE"));
        assert!(query.contains("JOIN effective_active_messages active"));
        assert!(query.contains("messages.id = active.id"));
        assert!(query.contains("messages.conversation_id = active.conversation_id"));
        assert!(query.contains("messages.id = ANY($3)"));
        assert!(query.contains("messages.role IN ('user', 'assistant')"));
        assert!(query.contains("ORDER BY messages.created_at, messages.id"));
        assert!(!query.contains("LIMIT"));
        assert!(!query.contains('\\'));
    }

    #[test]
    fn table_fill_eligibility_counts_effective_messages_before_timestamp_filter() {
        for query in [
            table_fill_conversation_message_count_query(),
            table_fill_conversation_messages_since_query(),
        ] {
            assert!(query.contains("WITH RECURSIVE effective_active_messages"));
            assert!(query.contains("root.conversation_id = $1"));
            assert!(query.contains("conversations.user_id = $2"));
            assert!(!query.contains("conversations.status"));
            assert!(query.contains("root.is_active = TRUE"));
            assert!(query.contains("root.is_deleted = FALSE"));
            assert!(query.contains("child.parent_id = parent.id"));
            assert!(query.contains("child.conversation_id = parent.conversation_id"));
            assert!(query.contains("child.is_active = TRUE"));
            assert!(query.contains("child.is_deleted = FALSE"));
            assert!(query.contains("JOIN effective_active_messages active"));
            assert!(query.contains("messages.id = active.id"));
            assert!(query.contains("messages.conversation_id = active.conversation_id"));
        }

        let since_query = table_fill_conversation_messages_since_query();
        let cte_end = since_query
            .find("SELECT COUNT")
            .expect("count query should follow recursive CTE");
        assert!(!since_query[..cte_end].contains("messages.created_at"));
        assert!(since_query[cte_end..].contains("messages.created_at > $3"));
        assert!(!table_fill_conversation_message_count_query().contains("messages.created_at"));
    }

    #[test]
    fn table_fill_chat_summary_context_uses_one_effective_conversation_chain() {
        let source_query = table_fill_chat_summary_source_messages_query();
        let position_query = table_fill_chat_summary_position_query();

        for query in [&source_query, &position_query] {
            assert!(query.contains("WITH RECURSIVE effective_active_messages"));
            assert!(query.contains("root.conversation_id = $1"));
            assert!(query.contains("conversations.user_id = $2"));
            assert!(!query.contains("conversations.status"));
            assert!(query.contains("root.parent_id IS NULL"));
            assert!(query.contains("root.is_active = TRUE"));
            assert!(query.contains("root.is_deleted = FALSE"));
            assert!(query.contains("child.parent_id = parent.id"));
            assert!(query.contains("child.conversation_id = parent.conversation_id"));
            assert!(query.contains("child.is_active = TRUE"));
            assert!(query.contains("child.is_deleted = FALSE"));
            assert!(query.contains("messages.id = active.id"));
            assert!(query.contains("messages.conversation_id = active.conversation_id"));
            assert!(!query.contains("LIMIT"));
        }

        assert!(source_query.contains("messages.id = ANY($3)"));
        assert!(source_query.contains("conversations.character_id = $4"));
        assert!(source_query.contains("ORDER BY messages.created_at, messages.id"));
        assert!(position_query.contains("(messages.created_at, messages.id) <= ($3, $4)"));
        let cte_end = position_query
            .find("SELECT COUNT")
            .expect("position count should follow recursive CTE");
        assert!(!position_query[..cte_end].contains("messages.created_at"));
    }
}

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
        "WITH RECURSIVE effective_active_messages(id, conversation_id) AS ( \
       SELECT root.id, root.conversation_id \
       FROM messages root \
       JOIN conversations ON root.conversation_id = conversations.id \
       WHERE conversations.user_id = $1 \
         AND conversations.character_id = $2 \
         {conversation_status_filter}\
         AND root.parent_id IS NULL \
         AND root.is_active = TRUE AND root.is_deleted = FALSE \
       UNION ALL \
       SELECT child.id, child.conversation_id \
       FROM messages child \
       JOIN effective_active_messages parent \
         ON child.parent_id = parent.id \
        AND child.conversation_id = parent.conversation_id \
       WHERE child.is_active = TRUE AND child.is_deleted = FALSE \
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
                messages.content, messages.created_at \
         FROM messages \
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
                messages.content, messages.created_at \
         FROM messages \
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
}

pub(crate) fn all_owned_conversation_effective_messages_cte() -> String {
    "WITH RECURSIVE effective_active_messages(id, parent_id, conversation_id) AS ( \
       SELECT head.id, head.parent_id, head.conversation_id \
       FROM conversations \
       JOIN chat_messages head ON head.id = conversations.active_message_id \
       WHERE conversations.user_id = $1 \
         AND conversations.character_id = $2 \
         AND head.deleted_at IS NULL \
       UNION ALL \
       SELECT parent.id, parent.parent_id, parent.conversation_id \
       FROM chat_messages parent \
       JOIN effective_active_messages child \
         ON child.parent_id = parent.id \
        AND child.conversation_id = parent.conversation_id \
       WHERE parent.deleted_at IS NULL \
     ) "
    .to_string()
}

#[cfg(test)]
mod tests {
    use super::all_owned_conversation_effective_messages_cte;

    #[test]
    fn all_owned_conversation_cte_is_status_neutral() {
        let query = all_owned_conversation_effective_messages_cte();

        assert!(query.contains("WITH RECURSIVE effective_active_messages"));
        assert!(query.contains("conversations.user_id = $1"));
        assert!(query.contains("conversations.character_id = $2"));
        assert!(!query.contains("conversations.status"));
        assert!(query.contains("conversations.active_message_id"));
        assert!(query.contains("head.deleted_at IS NULL"));
        assert!(query.contains("child.parent_id = parent.id"));
        assert!(query.contains("child.conversation_id = parent.conversation_id"));
        assert!(query.contains("parent.deleted_at IS NULL"));
    }
}

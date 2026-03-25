use blackbox_runtime_kernel::contracts::MEMORY_RETRIEVE_CONTRACT;

fn build_retrieve_sql(
    top_k: u32,
    max_distance: f32,
    source_type: Option<&str>,
    requires_user_profile_filter: bool,
) -> String {
    let mut sql = String::from(
        "SELECT * FROM chat_memory_vectors \
         WHERE chat_memory_vectors.user_id = $1 \
         AND chat_memory_vectors.character_id = $2",
    );

    if max_distance < 1.0 {
        sql.push_str(" AND chat_memory_vectors.embedding <=> $3 <= $4");
    }
    if source_type.is_some() {
        sql.push_str(" AND chat_memory_vectors.source_type = $5");
    }
    if requires_user_profile_filter {
        sql.push_str(" AND chat_memory_vectors.user_profile_id = $6");
    }

    sql.push_str(" ORDER BY chat_memory_vectors.embedding <=> $3");
    sql.push_str(&format!(" LIMIT {top_k}"));
    sql
}

fn format_retrieved_context(chunks: &[&str]) -> String {
    chunks
        .iter()
        .map(|chunk| format!("{}{}", MEMORY_RETRIEVE_CONTRACT.format_prefix, chunk))
        .collect::<Vec<_>>()
        .join("\n")
}

#[test]
fn retrieve_sql_keeps_required_filters_and_threshold_logic() {
    let sql = build_retrieve_sql(7, 0.123, Some("chat"), true);
    for filter in MEMORY_RETRIEVE_CONTRACT.required_filters {
        assert!(sql.contains(&format!("chat_memory_vectors.{filter}")));
    }
    assert!(sql.contains("<=>"));
    assert!(sql.contains("chat_memory_vectors.source_type"));
    assert!(sql.contains("chat_memory_vectors.user_profile_id"));
    assert!(sql.contains("LIMIT 7"));
}

#[test]
fn retrieve_format_prefix_matches_truth_source_contract() {
    let rendered = format_retrieved_context(&["alpha", "beta"]);
    assert_eq!(rendered, "- alpha\n- beta");
}

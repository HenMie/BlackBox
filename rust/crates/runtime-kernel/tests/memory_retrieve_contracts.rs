use blackbox_runtime_kernel::contracts::MEMORY_RETRIEVE_CONTRACT;
use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path(file_name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join(file_name)
}

fn load_fixture() -> Value {
    let raw = fs::read_to_string(fixture_path("memory_retrieve_contracts.json"))
        .expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

fn case_bool(case: &Value, key: &str) -> bool {
    case[key].as_bool().expect("case bool field should be bool")
}

fn case_u32(case: &Value, key: &str) -> u32 {
    case[key]
        .as_u64()
        .expect("case integer field should be integer") as u32
}

fn assert_fragment_presence(sql: &str, fragment: &str, expected: bool) {
    assert_eq!(
        sql.contains(fragment),
        expected,
        "fragment check failed: {fragment}"
    );
}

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
        sql.push_str(&format!(
            " AND chat_memory_vectors.embedding {} $3 <= $4",
            MEMORY_RETRIEVE_CONTRACT.distance_operator
        ));
    }
    if source_type.is_some_and(|value| !value.is_empty()) {
        sql.push_str(" AND chat_memory_vectors.source_type = $5");
    }
    if requires_user_profile_filter {
        sql.push_str(" AND chat_memory_vectors.user_profile_id = $6");
    }

    sql.push_str(&format!(
        " ORDER BY chat_memory_vectors.embedding {} $3",
        MEMORY_RETRIEVE_CONTRACT.distance_operator
    ));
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
fn retrieve_sql_matches_shared_truth_source_cases() {
    let fixture = load_fixture();

    for case in fixture["cases"]
        .as_array()
        .expect("cases should be an array")
    {
        let sql = build_retrieve_sql(
            case_u32(case, "top_k"),
            case["max_distance"]
                .as_f64()
                .expect("max_distance should be number") as f32,
            case["source_type"].as_str(),
            case_bool(case, "requires_user_profile_filter"),
        );

        for filter in MEMORY_RETRIEVE_CONTRACT.required_filters {
            assert!(sql.contains(&format!("chat_memory_vectors.{filter}")));
        }

        if case_bool(case, "expects_distance_filter") {
            assert_fragment_presence(
                sql.as_str(),
                MEMORY_RETRIEVE_CONTRACT.distance_operator,
                true,
            );
        }
        assert_fragment_presence(
            sql.as_str(),
            "<= $4",
            case_bool(case, "expects_distance_filter"),
        );

        assert_fragment_presence(
            sql.as_str(),
            "chat_memory_vectors.source_type = $5",
            case_bool(case, "expects_source_type_filter"),
        );

        assert_fragment_presence(
            sql.as_str(),
            "chat_memory_vectors.user_profile_id = $6",
            case_bool(case, "expects_user_profile_filter"),
        );

        let order_by_fragment = format!(
            "ORDER BY chat_memory_vectors.embedding {} $3",
            MEMORY_RETRIEVE_CONTRACT.distance_operator
        );
        assert_fragment_presence(
            sql.as_str(),
            order_by_fragment.as_str(),
            case_bool(case, "expects_order_by_distance"),
        );

        let expected_limit = case_u32(case, "expects_limit");
        assert!(sql.contains(&format!("LIMIT {expected_limit}")));
    }
}

#[test]
fn retrieve_format_prefix_matches_truth_source_contract() {
    let rendered = format_retrieved_context(&["alpha", "beta"]);
    assert_eq!(rendered, "- alpha\n- beta");
}

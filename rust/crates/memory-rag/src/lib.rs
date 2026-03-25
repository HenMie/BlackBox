use blackbox_runtime_kernel::{DomainError, MEMORY_RETRIEVE_CONTRACT};

#[derive(Debug, Clone, PartialEq)]
pub struct RetrieveRequest<'a> {
    pub top_k: u32,
    pub max_distance: f32,
    pub source_type: Option<&'a str>,
    pub has_user_profile_filter: bool,
}

#[derive(Debug, Clone, PartialEq)]
pub struct RetrieveQuerySpec<'a> {
    pub required_filters: [&'static str; 2],
    pub limit: u32,
    pub max_distance: Option<f32>,
    pub source_type: Option<&'a str>,
    pub has_user_profile_filter: bool,
    pub distance_operator: Option<&'static str>,
}

pub fn build_retrieve_query_spec<'a>(
    request: &RetrieveRequest<'a>,
) -> Result<RetrieveQuerySpec<'a>, DomainError> {
    if request.top_k == 0 {
        return Err(DomainError::InvalidInput(
            "top_k must be greater than zero".to_string(),
        ));
    }

    Ok(RetrieveQuerySpec {
        required_filters: MEMORY_RETRIEVE_CONTRACT.required_filters,
        limit: request.top_k,
        max_distance: (request.max_distance < 1.0).then_some(request.max_distance),
        source_type: request.source_type,
        has_user_profile_filter: request.has_user_profile_filter,
        distance_operator: (request.max_distance < 1.0).then_some("<=>"),
    })
}

pub fn format_retrieved_context<T: AsRef<str>>(chunks: &[T]) -> String {
    chunks
        .iter()
        .map(|chunk| {
            format!(
                "{}{}",
                MEMORY_RETRIEVE_CONTRACT.format_prefix,
                chunk.as_ref()
            )
        })
        .collect::<Vec<_>>()
        .join("\n")
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{RetrieveRequest, build_retrieve_query_spec, format_retrieved_context};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn query_spec_matches_shared_truth_source_cases() {
        let raw = fs::read_to_string(fixture_path("memory_retrieve_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        for case in json["cases"].as_array().expect("cases should be array") {
            let request = RetrieveRequest {
                top_k: case["top_k"].as_u64().expect("top_k should be integer") as u32,
                max_distance: case["max_distance"]
                    .as_f64()
                    .expect("max_distance should be number") as f32,
                source_type: case["source_type"].as_str(),
                has_user_profile_filter: case["requires_user_profile_filter"]
                    .as_bool()
                    .expect("requires_user_profile_filter should be bool"),
            };
            let spec = build_retrieve_query_spec(&request).expect("spec should build");

            assert_eq!(spec.required_filters, ["user_id", "character_id"]);
            assert_eq!(spec.limit, request.top_k);
            assert_eq!(spec.source_type, request.source_type);
            assert_eq!(
                spec.has_user_profile_filter,
                request.has_user_profile_filter
            );
            if request.max_distance < 1.0 {
                assert_eq!(spec.distance_operator, Some("<=>"));
                assert_eq!(spec.max_distance, Some(request.max_distance));
            } else {
                assert_eq!(spec.distance_operator, None);
                assert_eq!(spec.max_distance, None);
            }
        }
    }

    #[test]
    fn retrieved_context_format_matches_shared_prefix() {
        let rendered = format_retrieved_context(&["alpha", "beta"]);
        assert_eq!(rendered, "- alpha\n- beta");
    }

    #[test]
    fn zero_top_k_is_rejected() {
        let request = RetrieveRequest {
            top_k: 0,
            max_distance: 1.0,
            source_type: None,
            has_user_profile_filter: false,
        };
        let error = build_retrieve_query_spec(&request).expect_err("top_k=0 should fail");
        assert!(
            error
                .to_string()
                .contains("top_k must be greater than zero")
        );
    }
}

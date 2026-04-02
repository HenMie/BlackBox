use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillHttpErrorCase {
    pub status_code: u16,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillHttpErrorContracts {
    pub scheme_not_found: MemoryTableFillHttpErrorCase,
    pub block_not_found: MemoryTableFillHttpErrorCase,
}

pub fn memory_table_fill_http_error_contracts() -> MemoryTableFillHttpErrorContracts {
    MemoryTableFillHttpErrorContracts {
        scheme_not_found: MemoryTableFillHttpErrorCase {
            status_code: 404,
            detail: "Scheme not found".to_string(),
        },
        block_not_found: MemoryTableFillHttpErrorCase {
            status_code: 404,
            detail: "Block not found".to_string(),
        },
    }
}

pub fn materialize_memory_table_fill_scheme_not_found_error() -> MemoryTableFillHttpErrorCase {
    memory_table_fill_http_error_contracts().scheme_not_found
}

pub fn materialize_memory_table_fill_block_not_found_error() -> MemoryTableFillHttpErrorCase {
    memory_table_fill_http_error_contracts().block_not_found
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        MemoryTableFillHttpErrorContracts, materialize_memory_table_fill_block_not_found_error,
        materialize_memory_table_fill_scheme_not_found_error,
        memory_table_fill_http_error_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn memory_table_fill_http_error_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("memory_table_fill_http_error_contracts.json"))
            .expect("fixture should exist");
        let contracts: MemoryTableFillHttpErrorContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(memory_table_fill_http_error_contracts(), contracts);
    }

    #[test]
    fn materializers_reuse_contract_cases() {
        let contracts = memory_table_fill_http_error_contracts();
        assert_eq!(
            materialize_memory_table_fill_scheme_not_found_error(),
            contracts.scheme_not_found
        );
        assert_eq!(
            materialize_memory_table_fill_block_not_found_error(),
            contracts.block_not_found
        );
    }

    #[test]
    fn memory_table_fill_http_error_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("memory_table_fill_http_error_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "memory table-fill http error contracts should stay object-shaped"
        );
    }
}

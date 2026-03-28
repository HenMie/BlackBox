use serde::Serialize;

use crate::{
    MemoryRebuildActiveContracts, MemoryRebuildCancelledContracts, MemoryRebuildErrorContracts,
    MemoryRebuildEstimateContract, MemoryRebuildHttpErrorContracts, MemoryRebuildPayloadContracts,
    MemoryRebuildStartContracts, MemoryRebuildStatusShape, memory_rebuild_active_contracts,
    memory_rebuild_cancelled_contracts, memory_rebuild_error_contracts,
    memory_rebuild_estimate_contract, memory_rebuild_http_error_contracts,
    memory_rebuild_start_contracts, memory_rebuild_status_shapes,
};

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct MemoryRebuildContractCatalog {
    pub estimate: MemoryRebuildEstimateContract,
    pub start: MemoryRebuildStartContracts,
    pub active: MemoryRebuildActiveContracts,
    pub status_shapes: Vec<MemoryRebuildStatusShape>,
    pub cancelled: MemoryRebuildCancelledContracts,
    pub errors: MemoryRebuildErrorContracts,
    pub http_errors: MemoryRebuildHttpErrorContracts,
    pub payload_contracts: MemoryRebuildPayloadContracts,
}

pub fn memory_rebuild_contract_catalog() -> MemoryRebuildContractCatalog {
    MemoryRebuildContractCatalog {
        estimate: memory_rebuild_estimate_contract(),
        start: memory_rebuild_start_contracts(),
        active: memory_rebuild_active_contracts(),
        status_shapes: memory_rebuild_status_shapes(),
        cancelled: memory_rebuild_cancelled_contracts(),
        errors: memory_rebuild_error_contracts(),
        http_errors: memory_rebuild_http_error_contracts(),
        payload_contracts: serde_json::from_value(serde_json::json!({
            "start_payload": {
                "input": {
                    "mode": "all",
                    "start_from": 50
                },
                "expected": {
                    "character_id": "00000000-0000-0000-0000-000000000002",
                    "mode": "all",
                    "start_from": 50
                }
            },
            "default_start_payload": {
                "input": {
                    "mode": "vectors",
                    "start_from": null
                },
                "expected": {
                    "character_id": "00000000-0000-0000-0000-000000000002",
                    "mode": "vectors",
                    "start_from": 0
                }
            },
            "cancel_payload": {
                "input": {
                    "character_id": "00000000-0000-0000-0000-000000000002",
                    "mode": "all",
                    "start_from": 0
                },
                "discard": true,
                "expected": {
                    "character_id": "00000000-0000-0000-0000-000000000002",
                    "mode": "all",
                    "start_from": 0,
                    "cancel_discard": true
                }
            },
            "cancel_payload_noop": {
                "input": {
                    "character_id": "00000000-0000-0000-0000-000000000002",
                    "mode": "vectors",
                    "start_from": 0
                },
                "discard": false,
                "expected": {
                    "character_id": "00000000-0000-0000-0000-000000000002",
                    "mode": "vectors",
                    "start_from": 0
                }
            }
        }))
        .expect("payload contracts should deserialize"),
    }
}

#[cfg(test)]
mod tests {
    use super::memory_rebuild_contract_catalog;

    #[test]
    fn memory_rebuild_contract_catalog_contains_expected_surfaces() {
        let catalog = memory_rebuild_contract_catalog();
        assert_eq!(catalog.estimate.message_count, 100);
        assert_eq!(
            catalog.start.accepted_modes,
            vec!["vectors", "table_fill", "all"]
        );
        assert_eq!(catalog.status_shapes.len(), 4);
        assert_eq!(catalog.cancelled.cancel_response.discard, true);
        assert_eq!(catalog.http_errors.start_conflict.status_code, 409);
        assert_eq!(
            catalog.payload_contracts.cancel_payload.expected["cancel_discard"],
            serde_json::Value::Bool(true)
        );
    }
}

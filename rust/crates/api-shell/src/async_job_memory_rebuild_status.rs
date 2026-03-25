use serde::Serialize;

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MemoryRebuildStatusShape {
    pub status: &'static str,
    pub progress_present: bool,
    pub result_present: bool,
}

pub fn memory_rebuild_status_shapes() -> Vec<MemoryRebuildStatusShape> {
    vec![
        MemoryRebuildStatusShape {
            status: "running",
            progress_present: true,
            result_present: false,
        },
        MemoryRebuildStatusShape {
            status: "completed",
            progress_present: false,
            result_present: true,
        },
        MemoryRebuildStatusShape {
            status: "failed",
            progress_present: false,
            result_present: true,
        },
        MemoryRebuildStatusShape {
            status: "cancelled",
            progress_present: false,
            result_present: true,
        },
    ]
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::memory_rebuild_status_shapes;

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn memory_rebuild_status_shapes_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_memory_rebuild_status_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual =
            serde_json::to_value(memory_rebuild_status_shapes()).expect("shapes should serialize");
        assert_eq!(actual, json["shapes"]);
    }
}

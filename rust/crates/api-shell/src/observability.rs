use blackbox_runtime_kernel::{CandidateWriteDomain, RuntimeMode};
use serde::Serialize;

use crate::{
    PublicRouteFamilyMigrationContract, RuntimeDomainOwnershipSurface,
    public_route_family_migration_contracts, runtime_state_ownership_surfaces,
    runtime_state_write_owner,
};

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeStatePayload {
    pub runtime_mode: &'static str,
    pub write_owner: &'static str,
    pub production_write_allowed: bool,
    pub candidate_domains: Vec<&'static str>,
    pub ownership_surfaces: Vec<RuntimeDomainOwnershipSurface>,
    pub route_family_readiness: Vec<RuntimeRouteFamilyReadiness>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeRouteFamilyReadiness {
    pub route_family: String,
    pub readiness: &'static str,
    pub traffic_owner: String,
    pub db_write_owner: String,
    pub rollback_target: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeMetricsPayload {
    pub runtime_mode: &'static str,
    pub write_owner: &'static str,
    pub production_write_allowed: bool,
    pub route_family_counts: RuntimeRouteFamilyReadinessCounts,
    pub ownership_surface_counts: RuntimeOwnershipSurfaceCounts,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeRouteFamilyReadinessCounts {
    pub disabled: usize,
    pub shadow: usize,
    pub candidate_write: usize,
    pub rust_owner: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeOwnershipSurfaceCounts {
    pub python: usize,
    pub rust: usize,
    pub hybrid: usize,
}

pub fn runtime_state_payload(mode: RuntimeMode) -> RuntimeStatePayload {
    let production_write_allowed = matches!(mode, RuntimeMode::CandidateWrite);
    RuntimeStatePayload {
        runtime_mode: mode.as_str(),
        write_owner: runtime_state_write_owner(production_write_allowed),
        production_write_allowed,
        candidate_domains: CandidateWriteDomain::ALL
            .map(CandidateWriteDomain::as_str)
            .to_vec(),
        ownership_surfaces: runtime_state_ownership_surfaces(production_write_allowed),
        route_family_readiness: runtime_route_family_readiness(),
    }
}

pub fn runtime_metrics_payload(mode: RuntimeMode) -> RuntimeMetricsPayload {
    let state = runtime_state_payload(mode);
    let mut route_family_counts = RuntimeRouteFamilyReadinessCounts {
        disabled: 0,
        shadow: 0,
        candidate_write: 0,
        rust_owner: 0,
    };
    for route in &state.route_family_readiness {
        match route.readiness {
            "disabled" => route_family_counts.disabled += 1,
            "shadow" => route_family_counts.shadow += 1,
            "candidate_write" => route_family_counts.candidate_write += 1,
            "rust_owner" => route_family_counts.rust_owner += 1,
            _ => {}
        }
    }

    let mut ownership_surface_counts = RuntimeOwnershipSurfaceCounts {
        python: 0,
        rust: 0,
        hybrid: 0,
    };
    for surface in &state.ownership_surfaces {
        match surface.owner.as_str() {
            "python" | "Python" => ownership_surface_counts.python += 1,
            "rust" | "Rust" => ownership_surface_counts.rust += 1,
            owner if owner.starts_with("hybrid") => ownership_surface_counts.hybrid += 1,
            _ => {}
        }
    }

    RuntimeMetricsPayload {
        runtime_mode: state.runtime_mode,
        write_owner: state.write_owner,
        production_write_allowed: state.production_write_allowed,
        route_family_counts,
        ownership_surface_counts,
    }
}

pub fn runtime_route_family_readiness() -> Vec<RuntimeRouteFamilyReadiness> {
    public_route_family_migration_contracts()
        .contracts
        .into_iter()
        .map(|contract| {
            let readiness = route_family_readiness_flag(&contract);
            RuntimeRouteFamilyReadiness {
                route_family: contract.route_family,
                readiness,
                traffic_owner: contract.traffic_owner,
                db_write_owner: contract.db_write_owner,
                rollback_target: contract.rollback_target,
                stop_line: contract.stop_line,
            }
        })
        .collect()
}

fn route_family_readiness_flag(contract: &PublicRouteFamilyMigrationContract) -> &'static str {
    if contract.cutover_ready {
        return "rust_owner";
    }

    let traffic = contract.traffic_owner.as_str();
    let writes = contract.db_write_owner.as_str();
    let rust_surface = contract.rust_public_surface.as_str();

    if traffic == "Python" && rust_surface.contains("no Rust") {
        return "disabled";
    }

    if writes.starts_with("hybrid")
        || writes.starts_with("Rust")
        || contract.job_emitter_owner.starts_with("Rust")
    {
        return "candidate_write";
    }

    if traffic.starts_with("hybrid")
        || rust_surface.contains("helper")
        || rust_surface.contains("contract")
        || rust_surface.contains("sidecar")
    {
        return "shadow";
    }

    "disabled"
}

#[cfg(test)]
mod tests {
    use blackbox_runtime_kernel::RuntimeMode;

    use super::{runtime_metrics_payload, runtime_state_payload};

    #[test]
    fn runtime_metrics_report_mode_owner_and_route_family_counts() {
        let state = runtime_state_payload(RuntimeMode::ReadOnlyParity);
        let metrics = runtime_metrics_payload(RuntimeMode::ReadOnlyParity);

        assert_eq!(metrics.runtime_mode, "read_only_parity");
        assert_eq!(metrics.write_owner, "python");
        assert!(!metrics.production_write_allowed);
        assert_eq!(
            metrics.route_family_counts.disabled
                + metrics.route_family_counts.shadow
                + metrics.route_family_counts.candidate_write
                + metrics.route_family_counts.rust_owner,
            state.route_family_readiness.len()
        );
        assert!(metrics.route_family_counts.candidate_write > 0);
        assert!(metrics.route_family_counts.shadow > 0);
        assert!(metrics.route_family_counts.disabled > 0);
    }

    #[test]
    fn runtime_metrics_track_candidate_write_ownership_surfaces() {
        let metrics = runtime_metrics_payload(RuntimeMode::CandidateWrite);

        assert_eq!(metrics.runtime_mode, "candidate_write");
        assert_eq!(metrics.write_owner, "hybrid");
        assert!(metrics.production_write_allowed);
        assert!(metrics.ownership_surface_counts.rust > 0);
        assert_eq!(metrics.ownership_surface_counts.python, 0);
    }
}

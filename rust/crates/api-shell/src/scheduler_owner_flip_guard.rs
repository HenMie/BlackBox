use crate::{
    BACKUP_CRON_SCHEDULER_DOMAIN, DIARY_CRON_SCHEDULER_DOMAIN, MOMENTS_CRON_SCHEDULER_DOMAIN,
};
use serde::{Deserialize, Serialize};

pub const SCHEDULER_OWNER_FLIP_GUARD_STOP_LINE: &str = "Scheduler owner-flip guard is Phase 2 prep only: it turns job-semantics approval, live scheduler uniqueness, old-emitter shutdown, no-dual-scheduler, rollback behavior, and rollback-target evidence into an explicit decision gate before any backup/moments/diary Rust scheduler takeover; it does not acquire production cron locks, dispatch scheduled jobs, replace Python TaskIQ scheduler, prove live duplicate suppression, disable Python emitters, transfer artifact or auto-generation ownership, or retire Python.";
pub const SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS: [&str; 3] = [
    BACKUP_CRON_SCHEDULER_DOMAIN,
    MOMENTS_CRON_SCHEDULER_DOMAIN,
    DIARY_CRON_SCHEDULER_DOMAIN,
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerOwnerFlipGuardInput {
    pub domain: String,
    pub job_semantics_adr_approved: bool,
    pub rust_scheduler_runtime_ready: bool,
    pub live_scheduler_uniqueness_proven: bool,
    pub python_old_emitter_shutdown_proven: bool,
    pub no_dual_scheduler_observed: bool,
    pub rollback_behavior_recorded: bool,
    pub in_flight_duplicate_policy_recorded: bool,
    pub rollback_target_verified: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerOwnerFlipGuardDecision {
    pub domain: String,
    pub rust_scheduler_owner_flip_allowed: bool,
    pub missing_evidence: Vec<&'static str>,
    pub current_owner: &'static str,
    pub required_rollback_policy: &'static str,
    pub stop_line: &'static str,
}

pub fn evaluate_scheduler_owner_flip_guard(
    input: SchedulerOwnerFlipGuardInput,
) -> SchedulerOwnerFlipGuardDecision {
    let mut missing_evidence = Vec::new();
    if !is_supported_cron_domain(&input.domain) {
        missing_evidence.push("domain must be backup_cron, moments_cron, or diary_cron");
    }
    if !input.job_semantics_adr_approved {
        missing_evidence.push("job semantics ADR approval is missing");
    }
    if !input.rust_scheduler_runtime_ready {
        missing_evidence.push("Rust scheduler runtime readiness is not proven");
    }
    if !input.live_scheduler_uniqueness_proven {
        missing_evidence.push("live scheduler uniqueness proof is missing");
    }
    if !input.python_old_emitter_shutdown_proven {
        missing_evidence.push("Python old-emitter shutdown proof is missing");
    }
    if !input.no_dual_scheduler_observed {
        missing_evidence.push("no-dual-scheduler evidence is missing");
    }
    if !input.rollback_behavior_recorded {
        missing_evidence.push("scheduler rollback behavior is not recorded");
    }
    if !input.in_flight_duplicate_policy_recorded {
        missing_evidence.push("in-flight duplicate rollback policy is not recorded");
    }
    if !input.rollback_target_verified {
        missing_evidence.push("Python rollback target verification is missing");
    }

    SchedulerOwnerFlipGuardDecision {
        domain: input.domain,
        rust_scheduler_owner_flip_allowed: missing_evidence.is_empty(),
        missing_evidence,
        current_owner: "python TaskIQ scheduler / Python cron emitter lane",
        required_rollback_policy: "prove one scheduler owner per schedule key, drain or suppress duplicate in-flight runs, record rollback behavior, and verify Python rollback target before widening cron ownership",
        stop_line: SCHEDULER_OWNER_FLIP_GUARD_STOP_LINE,
    }
}

fn is_supported_cron_domain(domain: &str) -> bool {
    SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS.contains(&domain)
}

#[cfg(test)]
mod tests {
    use super::{
        SCHEDULER_OWNER_FLIP_GUARD_STOP_LINE, SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS,
        SchedulerOwnerFlipGuardInput, evaluate_scheduler_owner_flip_guard,
    };
    use crate::{
        BACKUP_CRON_SCHEDULER_DOMAIN, DIARY_CRON_SCHEDULER_DOMAIN, MOMENTS_CRON_SCHEDULER_DOMAIN,
    };

    fn ready_input(domain: &str) -> SchedulerOwnerFlipGuardInput {
        SchedulerOwnerFlipGuardInput {
            domain: domain.to_string(),
            job_semantics_adr_approved: true,
            rust_scheduler_runtime_ready: true,
            live_scheduler_uniqueness_proven: true,
            python_old_emitter_shutdown_proven: true,
            no_dual_scheduler_observed: true,
            rollback_behavior_recorded: true,
            in_flight_duplicate_policy_recorded: true,
            rollback_target_verified: true,
        }
    }

    #[test]
    fn scheduler_owner_flip_guard_blocks_current_missing_evidence() {
        let decision = evaluate_scheduler_owner_flip_guard(SchedulerOwnerFlipGuardInput {
            domain: BACKUP_CRON_SCHEDULER_DOMAIN.to_string(),
            job_semantics_adr_approved: false,
            rust_scheduler_runtime_ready: false,
            live_scheduler_uniqueness_proven: false,
            python_old_emitter_shutdown_proven: false,
            no_dual_scheduler_observed: false,
            rollback_behavior_recorded: false,
            in_flight_duplicate_policy_recorded: false,
            rollback_target_verified: false,
        });

        assert!(!decision.rust_scheduler_owner_flip_allowed);
        assert!(
            decision
                .missing_evidence
                .contains(&"job semantics ADR approval is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"live scheduler uniqueness proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"Python old-emitter shutdown proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"no-dual-scheduler evidence is missing")
        );
        assert!(decision.current_owner.contains("python TaskIQ scheduler"));
    }

    #[test]
    fn scheduler_owner_flip_guard_allows_only_when_every_domain_gate_is_present() {
        assert_eq!(
            SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS,
            [
                BACKUP_CRON_SCHEDULER_DOMAIN,
                MOMENTS_CRON_SCHEDULER_DOMAIN,
                DIARY_CRON_SCHEDULER_DOMAIN,
            ]
        );
        for domain in SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS {
            let decision = evaluate_scheduler_owner_flip_guard(ready_input(domain));

            assert_eq!(decision.domain, domain);
            assert!(decision.rust_scheduler_owner_flip_allowed);
            assert!(decision.missing_evidence.is_empty());
            assert!(
                decision
                    .required_rollback_policy
                    .contains("one scheduler owner per schedule key")
            );
            assert!(
                decision
                    .required_rollback_policy
                    .contains("verify Python rollback target")
            );
        }
    }

    #[test]
    fn scheduler_owner_flip_guard_rejects_unsupported_domains() {
        let decision = evaluate_scheduler_owner_flip_guard(ready_input("table_fill"));

        assert!(!decision.rust_scheduler_owner_flip_allowed);
        assert!(
            decision
                .missing_evidence
                .contains(&"domain must be backup_cron, moments_cron, or diary_cron")
        );
    }

    #[test]
    fn scheduler_owner_flip_guard_stop_line_is_non_runtime_handoff() {
        assert!(SCHEDULER_OWNER_FLIP_GUARD_STOP_LINE.contains("Phase 2 prep only"));
        assert!(SCHEDULER_OWNER_FLIP_GUARD_STOP_LINE.contains("job-semantics approval"));
        assert!(SCHEDULER_OWNER_FLIP_GUARD_STOP_LINE.contains("no-dual-scheduler"));
        assert!(
            SCHEDULER_OWNER_FLIP_GUARD_STOP_LINE.contains("does not acquire production cron locks")
        );
        assert!(SCHEDULER_OWNER_FLIP_GUARD_STOP_LINE.contains("replace Python TaskIQ scheduler"));
        assert!(SCHEDULER_OWNER_FLIP_GUARD_STOP_LINE.contains("retire Python"));
    }
}

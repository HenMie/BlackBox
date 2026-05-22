use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RuntimeJobQueueContract {
    pub domain: String,
    pub queue: String,
    pub task_name: String,
    pub producer_owner: String,
    pub consumer_owner: String,
    pub status_owner: String,
    pub idempotency_key: String,
    pub retry_policy: String,
    pub visibility_timeout: String,
    pub dead_letter: String,
    pub rollback_target: String,
    pub in_flight_rollback_policy: String,
    pub dual_completion_window: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RuntimeJobQueueContracts {
    pub contracts: Vec<RuntimeJobQueueContract>,
}

pub fn runtime_job_queue_contracts() -> RuntimeJobQueueContracts {
    RuntimeJobQueueContracts {
        contracts: vec![
            RuntimeJobQueueContract {
                domain: "memory_writeback_execute".to_string(),
                queue: "rust-memory-writeback".to_string(),
                task_name: "rust.memory_writeback.execute".to_string(),
                producer_owner: "rust candidate_write".to_string(),
                consumer_owner: "rust memory-writeback-worker".to_string(),
                status_owner: "rust for skipped/error terminal progress; python finalize for ok/partial_error auto-fill follow-up".to_string(),
                idempotency_key: "implicit command identity: user_id + conversation_id + ordered message_ids; no durable queue-level idempotency key yet".to_string(),
                retry_policy: "none at Redis list layer; worker error exits and must be supervised by the runtime unit".to_string(),
                visibility_timeout: "none; Redis BRPOP removes the item when consumed".to_string(),
                dead_letter: "none; terminal progress/error status is the current failure surface".to_string(),
                rollback_target: "Python TaskIQ memory_writeback_task / memory_writeback_finalize_task".to_string(),
                in_flight_rollback_policy: "drain: let already-claimed Rust execute messages finish to a terminal progress state; rollback keeps Python finalize as the follow-up owner and does not requeue the same command into both runtimes".to_string(),
                dual_completion_window: "forbidden: Rust execute and Python memory_writeback_task must not both process the same ordered message_ids; Python finalize is allowed only as the explicit Rust follow-up path".to_string(),
                stop_line: "Rust execute ownership does not retire the Python auto-fill/result-shaping finalize path.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "memory_writeback_finalize".to_string(),
                queue: "taskiq".to_string(),
                task_name: "app.services.rag.writeback:memory_writeback_finalize_task".to_string(),
                producer_owner: "rust memory-writeback-worker".to_string(),
                consumer_owner: "python TaskIQ worker".to_string(),
                status_owner: "python".to_string(),
                idempotency_key: "inherits TaskIQ payload identity; no Rust-owned durable idempotency key".to_string(),
                retry_policy: "TaskIQ/Python worker semantics".to_string(),
                visibility_timeout: "TaskIQ/Redis semantics".to_string(),
                dead_letter: "not proven in Rust runtime".to_string(),
                rollback_target: "Python TaskIQ worker".to_string(),
                in_flight_rollback_policy: "drain: already-emitted TaskIQ finalize messages finish in Python before any future Rust finalize owner is enabled".to_string(),
                dual_completion_window: "forbidden: Python finalize and a future Rust finalize must not both close out the same execute_result/message_ids".to_string(),
                stop_line: "Presence of this contract proves the Rust worker still hands successful/partial writeback follow-up back to Python.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "memory_rebuild_vectors".to_string(),
                queue: "rust-memory-rebuild".to_string(),
                task_name: "rust.memory_rebuild.execute".to_string(),
                producer_owner: "rust candidate_write memory_rebuild_runtime start".to_string(),
                consumer_owner: "rust memory-rebuild-worker".to_string(),
                status_owner: "rust vectors-mode AsyncJob progress/result/cancel/discard".to_string(),
                idempotency_key: "active-job/advisory-lock guard before enqueue; queue payload carries job_id".to_string(),
                retry_policy: "none at Redis list layer; failed execution writes AsyncJob failed status and the worker continues".to_string(),
                visibility_timeout: "none; Redis BRPOP removes the item when consumed".to_string(),
                dead_letter: "none; AsyncJob failed status is the current failure surface".to_string(),
                rollback_target: "Python memory_rebuild_task".to_string(),
                in_flight_rollback_policy: "drain: active Rust vectors jobs finish or write failed/cancelled AsyncJob status before rollback re-enables Python vectors ownership".to_string(),
                dual_completion_window: "forbidden: Python memory_rebuild_task and Rust memory-rebuild-worker must not both mutate vectors for the same AsyncJob job_id".to_string(),
                stop_line: "Vectors mode only; table_fill/all, auto-fill orchestration, scheduler ownership, and public /api/v1/memory traffic remain Python-owned.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "export_artifact_execute".to_string(),
                queue: "rust-export-artifact".to_string(),
                task_name: "rust.export.execute".to_string(),
                producer_owner: "rust public/internal export start".to_string(),
                consumer_owner: "rust export-worker".to_string(),
                status_owner: "rust AsyncJob export closeout".to_string(),
                idempotency_key: "job_id".to_string(),
                retry_policy: "Rust candidate worker has 3-attempt message contract; live operational promotion still not proven".to_string(),
                visibility_timeout: "none; Redis BRPOP removes the item when consumed, and failed candidate envelopes are requeued with attempts incremented".to_string(),
                dead_letter: "rust-export-artifact-dead-letter receives failed envelopes after 3 attempts; live storage/artifact handoff still not proven".to_string(),
                rollback_target: "Python export_user_task".to_string(),
                in_flight_rollback_policy: "drain: active Rust export job_id finishes through Rust closeout or fails/dead-letters before Python export_user_task rollback handles new export jobs".to_string(),
                dual_completion_window: "forbidden: Python export_user_task and Rust export-worker must not both write/close out the same export AsyncJob job_id".to_string(),
                stop_line: "Export trigger/worker retry progress is not storage/artifact owner handoff, production reliable-queue integration, or broad /api cutover.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "backup_artifact_execute".to_string(),
                queue: "rust-backup-artifact".to_string(),
                task_name: "rust.backup.execute".to_string(),
                producer_owner: "rust public/manual and cron backup start".to_string(),
                consumer_owner: "rust backup-worker".to_string(),
                status_owner: "rust AsyncJob backup closeout".to_string(),
                idempotency_key: "job_id + target_date".to_string(),
                retry_policy: "Rust candidate worker has 3-attempt message contract; live operational promotion still not proven".to_string(),
                visibility_timeout: "none; Redis BRPOP removes the item when consumed, and failed candidate envelopes are requeued with attempts incremented".to_string(),
                dead_letter: "rust-backup-artifact-dead-letter receives failed envelopes after 3 attempts; backup cleanup-coupled handoff and live storage/artifact ownership still not proven".to_string(),
                rollback_target: "Python backup_user_task / backup_cron_task".to_string(),
                in_flight_rollback_policy: "drain: active Rust backup job_id/target_date finishes through Rust closeout or fails/dead-letters before Python backup rollback handles new backup jobs".to_string(),
                dual_completion_window: "forbidden: Python backup_user_task/backup_cron_task and Rust backup-worker must not both write/close out the same backup AsyncJob job_id".to_string(),
                stop_line: "Manual/cron producer retry progress does not prove backup storage/artifact ownership, cleanup ownership, scheduler handoff, production reliable-queue integration, or rollback discoverability after real handoff.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "restore_trigger_to_python_taskiq".to_string(),
                queue: "taskiq".to_string(),
                task_name: "app.services.backup:restore_user_task".to_string(),
                producer_owner: "rust exact-match restore trigger when candidate_write is enabled".to_string(),
                consumer_owner: "python TaskIQ restore worker".to_string(),
                status_owner: "python restore runtime/import closeout".to_string(),
                idempotency_key: "TaskIQ task payload with user_id + filename; no Rust restore executor idempotency key".to_string(),
                retry_policy: "TaskIQ/Python worker semantics".to_string(),
                visibility_timeout: "TaskIQ/Redis semantics".to_string(),
                dead_letter: "not proven in Rust runtime".to_string(),
                rollback_target: "Python POST /api/v1/data/restore router and restore_user_task".to_string(),
                in_flight_rollback_policy: "drain: already-enqueued Python restore_user_task jobs remain on Python; Rust exact-match trigger rollback switches new restore ingress back to Python router".to_string(),
                dual_completion_window: "forbidden: a future Rust restore executor must not run in parallel with Python restore_user_task for the same restore AsyncJob/filename".to_string(),
                stop_line: "Exact restore trigger ingress is not restore runtime, import closeout, uploads extraction, or storage/artifact rollback handoff.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "python_scheduler_cron_domains".to_string(),
                queue: "TaskIQ LabelScheduleSource".to_string(),
                task_name: "backup_cron_task / diary_cron_task / moment_cron_task".to_string(),
                producer_owner: "python TaskIQ scheduler".to_string(),
                consumer_owner: "python TaskIQ worker, with backup cron optionally delegating start to Rust candidate_write".to_string(),
                status_owner: "python domain services".to_string(),
                idempotency_key: "domain-specific Python guards; Rust scheduler lock scaffold exists but no production leader-election key is wired yet".to_string(),
                retry_policy: "TaskIQ/Python worker semantics".to_string(),
                visibility_timeout: "TaskIQ/Redis semantics".to_string(),
                dead_letter: "not proven in Rust scheduler".to_string(),
                rollback_target: "Python TaskIQ scheduler".to_string(),
                in_flight_rollback_policy: "drain: keep Python scheduler as sole production producer until Rust scheduler has a live lease proof; rollback leaves cron production on Python".to_string(),
                dual_completion_window: "forbidden: Python TaskIQ scheduler and a future Rust scheduler must not both emit the same schedule_key minute for backup/diary/moments".to_string(),
                stop_line: "Rust has no production scheduler owner or live Redis duplicate-suppression proof for diary/moments/full cron runtime yet.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "memory_rebuild_table_fill_all".to_string(),
                queue: "taskiq".to_string(),
                task_name: "app.services.memory_rebuild:memory_rebuild_task".to_string(),
                producer_owner: "python memory router and restore follow-up".to_string(),
                consumer_owner: "python TaskIQ worker".to_string(),
                status_owner: "python".to_string(),
                idempotency_key: "Python active-job/advisory-lock guard before enqueue".to_string(),
                retry_policy: "TaskIQ/Python worker semantics".to_string(),
                visibility_timeout: "TaskIQ/Redis semantics".to_string(),
                dead_letter: "not proven in Rust runtime".to_string(),
                rollback_target: "Python memory_rebuild_task".to_string(),
                in_flight_rollback_policy: "drain: table_fill/all jobs remain Python TaskIQ-owned; future rollback must let active Python jobs finish before any Rust table-fill owner is enabled".to_string(),
                dual_completion_window: "forbidden: Python table_fill/all and Rust vectors/table-fill runtimes must not both mutate the same rebuild AsyncJob job_id".to_string(),
                stop_line: "Rust vectors-mode runtime does not migrate table_fill/all or auto-fill orchestration.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "maintenance_error_log_cleanup".to_string(),
                queue: "rust-maintenance-error-log-cleanup".to_string(),
                task_name: "rust.maintenance.error_log_cleanup.execute".to_string(),
                producer_owner: "Rust admin cleanup trigger".to_string(),
                consumer_owner: "Rust maintenance worker candidate path".to_string(),
                status_owner: "Rust deleted-count result contract; no public job status endpoint".to_string(),
                idempotency_key: "maintenance_error_log_cleanup:{retention_days}:{requested_at_epoch_seconds}".to_string(),
                retry_policy: "Rust candidate worker has 3-attempt message contract; live retry/dead-letter store still not promoted".to_string(),
                visibility_timeout: "300000 ms Rust maintenance worker visibility window contract".to_string(),
                dead_letter: "rust-maintenance-error-log-cleanup-dead-letter queue receives failed envelopes after 3 attempts; live operational promotion still not proven".to_string(),
                rollback_target: "Python admin cleanup route and Python TaskIQ worker".to_string(),
                in_flight_rollback_policy: "drain: active Rust cleanup envelopes finish/retry/dead-letter before Python cleanup rollback handles new retention cleanup requests".to_string(),
                dual_completion_window: "forbidden: Python cleanup_error_logs_task and Rust maintenance worker must not both delete for the same retention_days/requested_at cleanup envelope".to_string(),
                stop_line: "Maintenance cleanup now has Rust trigger/worker candidate path with retry/dead-letter queue materialization, but Python stop-consuming, scheduler transfer, live operational proof, broad admin ownership, and Python retirement remain unproven.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "reliable_queue_scaffold".to_string(),
                queue: "rust-reliable-queue-scaffold".to_string(),
                task_name: "rust.reliable_queue.claim_ack_retry_dead_letter".to_string(),
                producer_owner: "rust Redis reliable-queue adapter candidate only; not wired to production workers".to_string(),
                consumer_owner: "rust Redis reliable-queue adapter candidate can RPOPLPUSH into a processing queue, ack with LREM, and LPUSH retry/dead-letter plans; export/backup and maintenance cleanup still use bounded candidate retry/dead-letter queues while other workers use current Redis list/BRPOP queues".to_string(),
                status_owner: "n/a scaffold; no production AsyncJob mutation".to_string(),
                idempotency_key: "required message field; validated before enqueue shape is accepted and preserved across Redis claim/retry plans".to_string(),
                retry_policy: "pure Rust claim/failure disposition plus Redis adapter candidate supports retry until max_attempts then dead-letter".to_string(),
                visibility_timeout: "pure Rust lease deadline model; Redis adapter candidate materializes ready/processing/dead-letter queue names and claim plans, but the generic reliable queue is not yet wired to all production queues".to_string(),
                dead_letter: "pure Rust dead-letter payload shape with original message, error, and failed_at timestamp; Redis adapter candidate can LPUSH the serialized dead-letter payload".to_string(),
                rollback_target: "current BRPOP/ListQueueBroker paths remain production rollback/current path until a domain-specific owner gate adopts the adapter".to_string(),
                in_flight_rollback_policy: "fail: Redis reliable-queue adapter candidate has no production in-flight work; any production adoption must choose drain/fail/requeue per domain before wiring".to_string(),
                dual_completion_window: "forbidden by contract only: scaffold adoption must not introduce a dual consumer over an existing Redis/TaskIQ queue without a domain-specific owner gate".to_string(),
                stop_line: "Reliable queue scaffold plus the Redis adapter candidate and the export/backup/maintenance retry-dead-letter candidates is Phase 2 prep only and does not replace TaskIQ, scheduler ownership, existing production worker dequeue paths, or any broad production job runtime.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "scheduler_lock_scaffold".to_string(),
                queue: "rust-scheduler-lock-scaffold".to_string(),
                task_name: "rust.scheduler_lock.acquire_or_suppress_duplicate".to_string(),
                producer_owner: "rust scaffold only; Python TaskIQ scheduler remains production producer".to_string(),
                consumer_owner: "n/a scheduler lock scaffold; no cron domain consumes through Rust scheduler yet".to_string(),
                status_owner: "n/a scaffold; no production AsyncJob or cron status mutation".to_string(),
                idempotency_key: "domain + schedule_key + run_at_epoch_ms lock key validates duplicate-suppression shape".to_string(),
                retry_policy: "expired lock reports retryable decision without claiming production scheduler ownership".to_string(),
                visibility_timeout: "Rust Redis adapter can materialize SET PX NX lock writes; not wired to production cron".to_string(),
                dead_letter: "n/a scaffold; no production scheduler dead-letter lane".to_string(),
                rollback_target: "Python TaskIQ scheduler remains current production and rollback path".to_string(),
                in_flight_rollback_policy: "fail: scaffold has no production in-flight work; any production adoption must define duplicate-suppression rollback before wiring cron".to_string(),
                dual_completion_window: "forbidden by contract only: scaffold adoption must not run alongside Python TaskIQ scheduler for the same schedule_key without a live lease owner proof".to_string(),
                stop_line: "Scheduler lock Redis adapter is Phase 2 prep only and does not replace Python TaskIQ scheduler, prove live duplicate-suppression under production cron, transfer diary/moments/full cron ownership, or retire Python.".to_string(),
            },
        ],
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::{RuntimeJobQueueContracts, runtime_job_queue_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn runtime_job_queue_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("runtime_job_queue_contracts.json"))
            .expect("fixture should exist");
        let contracts: RuntimeJobQueueContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(runtime_job_queue_contracts(), contracts);
    }
}

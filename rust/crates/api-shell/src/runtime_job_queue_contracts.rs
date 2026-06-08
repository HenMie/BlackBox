use serde::{Deserialize, Serialize};

use crate::config::{
    DEFAULT_BACKUP_QUEUE_NAME, DEFAULT_DIARY_DEAD_LETTER_QUEUE_NAME, DEFAULT_DIARY_QUEUE_NAME,
    DEFAULT_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME, DEFAULT_ERROR_LOG_CLEANUP_QUEUE_NAME,
    DEFAULT_EXPORT_QUEUE_NAME, DEFAULT_MEMORY_REBUILD_QUEUE_NAME,
    DEFAULT_MEMORY_WRITEBACK_QUEUE_NAME, DEFAULT_MOMENTS_DEAD_LETTER_QUEUE_NAME,
    DEFAULT_MOMENTS_QUEUE_NAME, DEFAULT_RESTORE_QUEUE_NAME, DEFAULT_TASK_QUEUE_NAME,
};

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

pub const RUNTIME_JOB_QUEUE_CONTRACT_DOMAINS: [&str; 16] = [
    "memory_writeback_execute",
    "memory_writeback_finalize",
    "memory_rebuild_vectors",
    "export_artifact_execute",
    "backup_artifact_execute",
    "restore_trigger_to_python_taskiq",
    "restore_artifact_execute",
    "python_scheduler_cron_domains",
    "moments_publish_ai_reply",
    "diary_generation",
    "memory_rebuild_table_fill_all",
    "memory_rebuild_table_fill_handoff_evidence",
    "maintenance_error_log_cleanup",
    "reliable_queue_scaffold",
    "scheduler_lock_scaffold",
    "scheduler_handoff_evidence",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RuntimeJobQueueContracts {
    pub contracts: Vec<RuntimeJobQueueContract>,
}

pub fn runtime_job_queue_contracts() -> RuntimeJobQueueContracts {
    RuntimeJobQueueContracts {
        contracts: vec![
            RuntimeJobQueueContract {
                domain: "memory_writeback_execute".to_string(),
                queue: DEFAULT_MEMORY_WRITEBACK_QUEUE_NAME.to_string(),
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
                queue: DEFAULT_TASK_QUEUE_NAME.to_string(),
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
                queue: DEFAULT_MEMORY_REBUILD_QUEUE_NAME.to_string(),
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
                queue: DEFAULT_EXPORT_QUEUE_NAME.to_string(),
                task_name: "rust.export.execute".to_string(),
                producer_owner: "rust public/internal export start".to_string(),
                consumer_owner: "rust export-worker".to_string(),
                status_owner: "rust AsyncJob export closeout".to_string(),
                idempotency_key: "job_id".to_string(),
                retry_policy: "Rust candidate worker has 3-attempt message contract; live operational promotion still not proven".to_string(),
                visibility_timeout: "Redis BRPOPLPUSH claims into rust-export-artifact-processing and writes a 300000 ms lease deadline into rust-export-artifact-processing-deadline; successful execution removes the processing payload and clears the processing-deadline index; failed candidate envelopes are removed from processing, cleared from processing-deadline, and then retried/dead-lettered; malformed or wrong-task processing payloads are removed into rust-export-artifact-dead-letter with diagnostic metadata and clear the processing-deadline index; expired processing-deadline entries move one processing payload back to rust-export-artifact per worker-loop iteration before the next blocking claim".to_string(),
                dead_letter: "rust-export-artifact-dead-letter receives failed envelopes after 3 attempts; live storage/artifact handoff still not proven".to_string(),
                rollback_target: "Python export_user_task".to_string(),
                in_flight_rollback_policy: "drain: active Rust export job_id finishes through Rust closeout or fails/dead-letters before Python export_user_task rollback handles new export jobs".to_string(),
                dual_completion_window: "forbidden: Python export_user_task and Rust export-worker must not both write/close out the same export AsyncJob job_id".to_string(),
                stop_line: "Export trigger/worker processing-queue retry progress is not storage/artifact owner handoff, generic reliable-queue adoption for all domains, or broad /api cutover.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "backup_artifact_execute".to_string(),
                queue: DEFAULT_BACKUP_QUEUE_NAME.to_string(),
                task_name: "rust.backup.execute".to_string(),
                producer_owner: "rust public/manual and cron backup start".to_string(),
                consumer_owner: "rust backup-worker".to_string(),
                status_owner: "rust AsyncJob backup closeout".to_string(),
                idempotency_key: "job_id + target_date".to_string(),
                retry_policy: "Rust candidate worker has 3-attempt message contract; live operational promotion still not proven".to_string(),
                visibility_timeout: "Redis BRPOPLPUSH claims into rust-backup-artifact-processing and writes a 300000 ms lease deadline into rust-backup-artifact-processing-deadline; successful execution removes the processing payload and clears the processing-deadline index; failed candidate envelopes are removed from processing, cleared from processing-deadline, and then retried/dead-lettered; malformed or wrong-task processing payloads are removed into rust-backup-artifact-dead-letter with diagnostic metadata and clear the processing-deadline index; expired processing-deadline entries move one processing payload back to rust-backup-artifact per worker-loop iteration before the next blocking claim".to_string(),
                dead_letter: "rust-backup-artifact-dead-letter receives failed envelopes after 3 attempts; backup cleanup-coupled handoff and live storage/artifact ownership still not proven".to_string(),
                rollback_target: "Python backup_user_task / backup_cron_task".to_string(),
                in_flight_rollback_policy: "drain: active Rust backup job_id/target_date finishes through Rust closeout or fails/dead-letters before Python backup rollback handles new backup jobs".to_string(),
                dual_completion_window: "forbidden: Python backup_user_task/backup_cron_task and Rust backup-worker must not both write/close out the same backup AsyncJob job_id".to_string(),
                stop_line: "Manual/cron producer processing-queue retry progress does not prove backup storage/artifact ownership, cleanup ownership, scheduler handoff, generic reliable-queue adoption for all domains, or rollback discoverability after real handoff.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "restore_trigger_to_python_taskiq".to_string(),
                queue: DEFAULT_TASK_QUEUE_NAME.to_string(),
                task_name: "app.services.backup:restore_user_task".to_string(),
                producer_owner: "rust exact-match restore trigger when candidate_write is enabled and RUST_RESTORE_EXECUTOR_ENABLED is false".to_string(),
                consumer_owner: "python TaskIQ restore worker".to_string(),
                status_owner: "python restore runtime/import closeout".to_string(),
                idempotency_key: "TaskIQ task payload with user_id + filename; Rust executor candidate uses job_id + filename only when explicitly enabled".to_string(),
                retry_policy: "TaskIQ/Python worker semantics".to_string(),
                visibility_timeout: "TaskIQ/Redis semantics".to_string(),
                dead_letter: "not proven in Rust runtime".to_string(),
                rollback_target: "Python POST /api/v1/data/restore router and restore_user_task".to_string(),
                in_flight_rollback_policy: "drain: already-enqueued Python restore_user_task jobs remain on Python; disabling Rust restore executor sends new exact-match restore trigger jobs back to Python TaskIQ".to_string(),
                dual_completion_window: "forbidden: Rust restore executor and Python restore_user_task must not run in parallel for the same restore AsyncJob/filename".to_string(),
                stop_line: "Default exact restore trigger ingress remains Python restore runtime unless RUST_RESTORE_EXECUTOR_ENABLED is explicitly enabled; trigger ingress alone is not storage/artifact rollback handoff or broad /api cutover.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "restore_artifact_execute".to_string(),
                queue: DEFAULT_RESTORE_QUEUE_NAME.to_string(),
                task_name: "rust.restore.execute".to_string(),
                producer_owner: "rust exact-match restore trigger only when RUST_RESTORE_EXECUTOR_ENABLED=true".to_string(),
                consumer_owner: "rust restore-worker candidate path".to_string(),
                status_owner: "rust AsyncJob restore closeout plus Rust vector-rebuild follow-up enqueue".to_string(),
                idempotency_key: "job_id + filename".to_string(),
                retry_policy: "Rust candidate worker has 3-attempt message contract; live restore owner promotion still not proven".to_string(),
                visibility_timeout: "Redis BRPOPLPUSH claims into rust-restore-artifact-processing and writes a 300000 ms lease deadline into rust-restore-artifact-processing-deadline; successful execution removes the processing payload and clears the processing-deadline index; failed candidate envelopes are removed from processing, cleared from processing-deadline, and then retried/dead-lettered; malformed or wrong-task processing payloads are removed into rust-restore-artifact-dead-letter with diagnostic metadata and clear the processing-deadline index; expired processing-deadline entries move one processing payload back to rust-restore-artifact per worker-loop iteration before the next blocking claim".to_string(),
                dead_letter: "rust-restore-artifact-dead-letter receives failed envelopes after 3 attempts; restore storage/artifact handoff and live rollback are still not proven".to_string(),
                rollback_target: "Python restore_user_task and Python POST /api/v1/data/restore router".to_string(),
                in_flight_rollback_policy: "drain: active Rust restore job_id finishes through Rust closeout or fails/dead-letters before Python restore_user_task rollback handles new restore jobs".to_string(),
                dual_completion_window: "forbidden: Python restore_user_task and Rust restore-worker must not both import/close out the same restore AsyncJob job_id".to_string(),
                stop_line: "Restore executor candidate proves a flag-gated Rust worker path only; it does not prove old Python restore stop-consuming, storage/artifact ownership transfer, restore/import public family readiness, broad /api cutover, or Python retirement.".to_string(),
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
                domain: "moments_publish_ai_reply".to_string(),
                queue: DEFAULT_MOMENTS_QUEUE_NAME.to_string(),
                task_name: "rust.moments.publish.execute / rust.moments.ai_reply.execute".to_string(),
                producer_owner: "rust moments cron lease-gated dispatch plan or future Rust moments interaction emitter; not production-wired".to_string(),
                consumer_owner: "rust moments worker contract only; Python moment_publish_task and moment_ai_reply_task remain production owners".to_string(),
                status_owner: "future Rust AIMoment/AIMomentInteraction closeout contract; Python remains current closeout owner".to_string(),
                idempotency_key: "moment_publish:{request_key}:{user_id}:{character_id}:{trigger_type} or moment_ai_reply:{interaction_id}".to_string(),
                retry_policy: "3-attempt Rust moments worker contract with retry delay; no live worker promotion proven".to_string(),
                visibility_timeout: "300000 ms Rust moments worker visibility window contract".to_string(),
                dead_letter: format!(
                    "{DEFAULT_MOMENTS_DEAD_LETTER_QUEUE_NAME} receives failed envelopes after 3 attempts; live stop-consuming handoff not proven"
                ),
                rollback_target: "Python moment_publish_task / moment_ai_reply_task".to_string(),
                in_flight_rollback_policy: "drain: future active Rust moments envelopes must finish/retry/dead-letter before Python moment_publish_task or moment_ai_reply_task rollback handles new jobs".to_string(),
                dual_completion_window: "forbidden: Python moment_publish_task/moment_ai_reply_task and a future Rust moments worker must not both create or close out the same AIMoment/AIMomentInteraction identity".to_string(),
                stop_line: "Moments worker contract materializes Rust task envelopes only; it is not LLM generation, AIMoment/AIMomentInteraction DB mutation ownership, scheduler handoff, Python worker shutdown, broad moments route ownership, or Python retirement.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "diary_generation".to_string(),
                queue: DEFAULT_DIARY_QUEUE_NAME.to_string(),
                task_name: "rust.diary.generate.execute".to_string(),
                producer_owner: "rust diary cron lease-gated dispatch plan; not production-wired".to_string(),
                consumer_owner: "rust diary worker contract only; Python diary_generation_task remains production owner".to_string(),
                status_owner: "future Rust AIDiaryEntry closeout contract; Python remains current closeout owner".to_string(),
                idempotency_key: "diary_generation:{target_date}:{user_id}:{character_id}".to_string(),
                retry_policy: "3-attempt Rust diary worker contract with retry delay; no live worker promotion proven".to_string(),
                visibility_timeout: "300000 ms Rust diary worker visibility window contract".to_string(),
                dead_letter: format!(
                    "{DEFAULT_DIARY_DEAD_LETTER_QUEUE_NAME} receives failed envelopes after 3 attempts; live stop-consuming handoff not proven"
                ),
                rollback_target: "Python diary_generation_task".to_string(),
                in_flight_rollback_policy: "drain: future active Rust diary envelopes must finish/retry/dead-letter before Python diary_generation_task rollback handles new jobs".to_string(),
                dual_completion_window: "forbidden: Python diary_generation_task and a future Rust diary worker must not both create or close out the same user_id/character_id/target_date diary identity".to_string(),
                stop_line: "Diary worker contract materializes Rust task envelopes only; it is not LLM generation, AIDiaryEntry/vector DB mutation ownership, scheduler handoff, Python worker shutdown, diary route ownership, or Python retirement.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "memory_rebuild_table_fill_all".to_string(),
                queue: DEFAULT_TASK_QUEUE_NAME.to_string(),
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
                domain: "memory_rebuild_table_fill_handoff_evidence".to_string(),
                queue: "rust-memory-rebuild-table-fill-handoff-evidence".to_string(),
                task_name: "rust.memory_rebuild.table_fill_handoff.evaluate".to_string(),
                producer_owner: "operator/leader decision packet for table_fill / all memory rebuild modes; not production-wired".to_string(),
                consumer_owner: "Rust memory_rebuild table_fill/all owner-flip guard evaluator only; Python memory_rebuild_task remains current production and rollback producer/consumer".to_string(),
                status_owner: "n/a decision evidence packet; no production AsyncJob mutation".to_string(),
                idempotency_key: "mode + AsyncJob job_id + rust_queue_name + old_owner_queue_name evidence tuple".to_string(),
                retry_policy: "n/a evidence packet; rollback policy must be recorded before any table_fill/all owner flip".to_string(),
                visibility_timeout: "n/a evidence packet; queue partition observation must include ready/processing queue depths and same AsyncJob proof".to_string(),
                dead_letter: "n/a evidence packet; no production table-fill/all dead-letter lane".to_string(),
                rollback_target: "Python memory_rebuild_task table_fill/all branch remains current production and rollback path".to_string(),
                in_flight_rollback_policy: "fail: evidence packet has no production in-flight work; any table_fill/all Rust queue adoption must record drain or requeue behavior for active AsyncJob work before wiring".to_string(),
                dual_completion_window: "forbidden by contract only: table_fill/all Rust queue adoption must prove no-dual-consumer and no simultaneous Python TaskIQ processing for the same AsyncJob before owner flip".to_string(),
                stop_line: "Memory rebuild table_fill/all handoff evidence records Rust table-fill runtime parity, finalize/token follow-up parity, Python old-emitter shutdown, queue partition, no-dual-consumer, in-flight rollback policy, and rollback-target evidence before any table_fill/all Rust queue adoption; it does not enqueue table_fill/all Rust jobs, does not disable Python producers, does not change TaskIQ discovery, does not wire Rust queues to production, does not migrate table-fill runtime ownership, does not transfer public memory route ownership, and does not retire Python.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "maintenance_error_log_cleanup".to_string(),
                queue: DEFAULT_ERROR_LOG_CLEANUP_QUEUE_NAME.to_string(),
                task_name: "rust.maintenance.error_log_cleanup.execute".to_string(),
                producer_owner: "Rust admin cleanup trigger".to_string(),
                consumer_owner: "Rust maintenance worker candidate path".to_string(),
                status_owner: "Rust deleted-count result contract; no public job status endpoint".to_string(),
                idempotency_key: "maintenance_error_log_cleanup:{retention_days}:{requested_at_epoch_seconds}".to_string(),
                retry_policy: "Rust candidate worker has processing-queue ack plus 3-attempt retry/dead-letter message contract; live operational promotion still not proven".to_string(),
                visibility_timeout: "Redis BRPOPLPUSH claims into rust-maintenance-error-log-cleanup-processing and writes a 300000 ms lease deadline into rust-maintenance-error-log-cleanup-processing-deadline; successful execution removes the processing payload and clears the processing-deadline index; failed candidate envelopes are removed from processing, cleared from processing-deadline, and then retried/dead-lettered; malformed or wrong-task processing payloads are removed into rust-maintenance-error-log-cleanup-dead-letter with diagnostic metadata and clear the processing-deadline index; expired processing-deadline entries move one processing payload back to rust-maintenance-error-log-cleanup per worker-loop iteration before the next blocking claim".to_string(),
                dead_letter: format!(
                    "{DEFAULT_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME} queue receives failed envelopes after 3 attempts; live operational promotion still not proven"
                ),
                rollback_target: "Python admin cleanup route and Python TaskIQ worker".to_string(),
                in_flight_rollback_policy: "drain: active Rust cleanup envelopes finish/retry/dead-letter before Python cleanup rollback handles new retention cleanup requests".to_string(),
                dual_completion_window: "forbidden: Python cleanup_error_logs_task and Rust maintenance worker must not both delete for the same retention_days/requested_at cleanup envelope".to_string(),
                stop_line: "Maintenance cleanup now has Rust trigger/worker candidate path with processing-deadline lease-index and retry/dead-letter queue materialization, but Python stop-consuming, scheduler transfer, live operational proof, broad admin ownership, and Python retirement remain unproven.".to_string(),
            },
            RuntimeJobQueueContract {
                domain: "reliable_queue_scaffold".to_string(),
                queue: "rust-reliable-queue-scaffold".to_string(),
                task_name: "rust.reliable_queue.claim_ack_retry_dead_letter".to_string(),
                producer_owner: "rust Redis reliable-queue adapter candidate only; not wired to production workers".to_string(),
                consumer_owner: "rust Redis reliable-queue adapter candidate can use an availability-gated Lua claim to RPOPLPUSH available or malformed messages into a processing queue, remove processing entries with LREM on ack/failure, LPUSH retry/dead-letter plans after failure removal, and dead-letter invalid processing payloads with raw-payload diagnostics; export/backup and maintenance cleanup still use bounded candidate retry/dead-letter queues while other workers use current Redis list/BRPOP queues".to_string(),
                status_owner: "n/a scaffold; no production AsyncJob mutation".to_string(),
                idempotency_key: "required message field; validated before enqueue shape is accepted and preserved across Redis claim/retry plans".to_string(),
                retry_policy: "pure Rust claim/failure disposition plus Redis adapter candidate supports retry until max_attempts then dead-letter".to_string(),
                visibility_timeout: "pure Rust lease deadline model; Redis adapter candidate materializes ready/processing/dead-letter queue names plus available_at_epoch_ms-gated claim plans, claim-cycle summaries that report the expired requeue batch before the next claim, a processing-deadline sorted-set index cleared on ack/retry/dead-letter, expired processing-payload requeue primitives including bounded batch drain, and read-only depth snapshots for ready/processing/dead-letter/deadline lanes, but the generic reliable queue is not yet wired to all production queues".to_string(),
                dead_letter: "pure Rust dead-letter payload shape with original message, error, and failed_at timestamp; Redis adapter candidate can LPUSH the serialized dead-letter payload and can move invalid processing payloads into the dead-letter queue with raw payload, optional task_name, parse error, and failed_at timestamp".to_string(),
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
            RuntimeJobQueueContract {
                domain: "scheduler_handoff_evidence".to_string(),
                queue: "rust-scheduler-handoff-evidence".to_string(),
                task_name: "rust.scheduler_handoff.evaluate".to_string(),
                producer_owner: "operator/leader decision packet for backup_cron / moments_cron / diary_cron; not production-wired".to_string(),
                consumer_owner: "Rust scheduler owner-flip guard evaluator only; Python TaskIQ scheduler remains current production and rollback producer".to_string(),
                status_owner: "n/a decision evidence packet; no production AsyncJob or cron status mutation".to_string(),
                idempotency_key: "domain + schedule_key + run_at_epoch_ms + rust_scheduler_owner_id evidence tuple".to_string(),
                retry_policy: "n/a evidence packet; rollback policy must be recorded before any scheduler owner flip".to_string(),
                visibility_timeout: "n/a evidence packet; live scheduler uniqueness observation must include lock key, Redis SET PX NX acquisition evidence, duplicate probe current owner evidence, remaining TTL evidence, and owner-checked release evidence".to_string(),
                dead_letter: "n/a evidence packet; no production scheduler dead-letter lane".to_string(),
                rollback_target: "Python TaskIQ scheduler remains current production and rollback path".to_string(),
                in_flight_rollback_policy: "fail: evidence packet has no production in-flight work; any scheduler adoption must record suppress/drain behavior for duplicate schedule_key runs before wiring cron".to_string(),
                dual_completion_window: "forbidden by contract only: backup/moments/diary Rust scheduler adoption must prove no-dual-scheduler for the same schedule_key before owner flip".to_string(),
                stop_line: "Scheduler handoff evidence records job-semantics approval, live scheduler uniqueness with Redis SET PX NX acquisition plus duplicate-probe owner evidence and owner-checked release evidence, Python old-emitter shutdown, no-dual-scheduler on the same schedule key and lock key, rollback behavior, in-flight duplicate policy, and rollback-target evidence before any backup/moments/diary Rust scheduler owner adoption; it does not acquire production cron locks, does not dispatch scheduled jobs, does not disable Python emitters, does not prove live duplicate-suppression under production cron, does not transfer scheduler ownership, and does not retire Python.".to_string(),
            },
        ],
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use crate::config::{
        DEFAULT_ERROR_LOG_CLEANUP_QUEUE_NAME, DEFAULT_RESTORE_QUEUE_NAME, DEFAULT_TASK_QUEUE_NAME,
    };
    use crate::default_runtime_job_queue_metric_names;

    use super::runtime_job_queue_contracts;
    use super::{RUNTIME_JOB_QUEUE_CONTRACT_DOMAINS, RuntimeJobQueueContracts};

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
        let actual_domains = contracts
            .contracts
            .iter()
            .map(|contract| contract.domain.as_str())
            .collect::<Vec<_>>();

        assert_eq!(
            actual_domains.as_slice(),
            &crate::runtime_job_queue_contracts::RUNTIME_JOB_QUEUE_CONTRACT_DOMAINS
        );

        assert_eq!(runtime_job_queue_contracts(), contracts);
    }

    #[test]
    fn runtime_job_queue_contracts_keep_default_metric_queue_names_aligned() {
        let contracts = runtime_job_queue_contracts();
        let defaults = default_runtime_job_queue_metric_names();

        let lookup = |domain: &str| {
            contracts
                .contracts
                .iter()
                .find(|contract| contract.domain == domain)
                .expect("queue contract should exist")
                .queue
                .as_str()
        };

        assert_eq!(
            lookup("memory_writeback_execute"),
            defaults.memory_writeback_queue_name
        );
        assert_eq!(
            lookup("memory_rebuild_vectors"),
            defaults.memory_rebuild_queue_name
        );
        assert_eq!(
            lookup("export_artifact_execute"),
            defaults.export_queue_name
        );
        assert_eq!(
            lookup("backup_artifact_execute"),
            defaults.backup_queue_name
        );
        assert_eq!(
            lookup("restore_trigger_to_python_taskiq"),
            defaults.task_queue_name
        );
        assert_eq!(
            lookup("restore_artifact_execute"),
            defaults.restore_queue_name
        );
        assert_eq!(
            lookup("moments_publish_ai_reply"),
            defaults.moments_queue_name
        );
        assert_eq!(lookup("diary_generation"), defaults.diary_queue_name);
        assert_eq!(
            lookup("maintenance_error_log_cleanup"),
            defaults.error_log_cleanup_queue_name
        );
    }

    #[test]
    fn runtime_job_queue_contracts_keep_restore_executor_and_scheduler_truth_explicit() {
        let contracts = runtime_job_queue_contracts();
        assert_eq!(
            contracts.contracts.len(),
            RUNTIME_JOB_QUEUE_CONTRACT_DOMAINS.len()
        );
        assert_eq!(
            contracts
                .contracts
                .iter()
                .map(|contract| contract.domain.as_str())
                .collect::<Vec<_>>(),
            RUNTIME_JOB_QUEUE_CONTRACT_DOMAINS
        );

        let lookup = |domain: &str| {
            contracts
                .contracts
                .iter()
                .find(|contract| contract.domain == domain)
                .expect("job queue contract should exist")
        };

        let restore_trigger = lookup("restore_trigger_to_python_taskiq");
        assert_eq!(restore_trigger.queue, DEFAULT_TASK_QUEUE_NAME);
        assert!(
            restore_trigger
                .producer_owner
                .contains("RUST_RESTORE_EXECUTOR_ENABLED is false")
        );
        assert_eq!(
            restore_trigger.consumer_owner,
            "python TaskIQ restore worker"
        );
        assert_eq!(
            restore_trigger.idempotency_key,
            "TaskIQ task payload with user_id + filename; Rust executor candidate uses job_id + filename only when explicitly enabled"
        );
        assert_eq!(restore_trigger.visibility_timeout, "TaskIQ/Redis semantics");
        assert_eq!(restore_trigger.dead_letter, "not proven in Rust runtime");
        assert_eq!(
            restore_trigger.rollback_target,
            "Python POST /api/v1/data/restore router and restore_user_task"
        );
        assert!(
            restore_trigger
                .in_flight_rollback_policy
                .contains("already-enqueued Python restore_user_task jobs remain on Python")
        );
        assert!(
            restore_trigger
                .dual_completion_window
                .contains("must not run in parallel")
        );

        let restore_executor = lookup("restore_artifact_execute");
        assert_eq!(restore_executor.queue, DEFAULT_RESTORE_QUEUE_NAME);
        assert!(
            restore_executor
                .producer_owner
                .contains("RUST_RESTORE_EXECUTOR_ENABLED=true")
        );
        assert_eq!(
            restore_executor.consumer_owner,
            "rust restore-worker candidate path"
        );
        assert_eq!(
            restore_executor.status_owner,
            "rust AsyncJob restore closeout plus Rust vector-rebuild follow-up enqueue"
        );
        assert_eq!(restore_executor.idempotency_key, "job_id + filename");
        assert_eq!(
            restore_executor.visibility_timeout,
            "Redis BRPOPLPUSH claims into rust-restore-artifact-processing and writes a 300000 ms lease deadline into rust-restore-artifact-processing-deadline; successful execution removes the processing payload and clears the processing-deadline index; failed candidate envelopes are removed from processing, cleared from processing-deadline, and then retried/dead-lettered; malformed or wrong-task processing payloads are removed into rust-restore-artifact-dead-letter with diagnostic metadata and clear the processing-deadline index; expired processing-deadline entries move one processing payload back to rust-restore-artifact per worker-loop iteration before the next blocking claim"
        );
        assert_eq!(
            restore_executor.dead_letter,
            "rust-restore-artifact-dead-letter receives failed envelopes after 3 attempts; restore storage/artifact handoff and live rollback are still not proven"
        );
        assert_eq!(
            restore_executor.rollback_target,
            "Python restore_user_task and Python POST /api/v1/data/restore router"
        );
        assert!(
            restore_executor
                .stop_line
                .contains("flag-gated Rust worker path only")
        );

        let scheduler_domains = lookup("python_scheduler_cron_domains");
        assert!(
            scheduler_domains
                .stop_line
                .contains("Rust has no production scheduler owner")
        );
        assert!(
            scheduler_domains
                .rollback_target
                .contains("Python TaskIQ scheduler")
        );
        assert_eq!(
            scheduler_domains.idempotency_key,
            "domain-specific Python guards; Rust scheduler lock scaffold exists but no production leader-election key is wired yet"
        );
        assert_eq!(
            scheduler_domains.visibility_timeout,
            "TaskIQ/Redis semantics"
        );
        assert_eq!(
            scheduler_domains.dead_letter,
            "not proven in Rust scheduler"
        );
    }

    #[test]
    fn runtime_job_queue_contracts_keep_cleanup_and_scaffold_prepared_but_not_owned() {
        let contracts = runtime_job_queue_contracts();
        let lookup = |domain: &str| {
            contracts
                .contracts
                .iter()
                .find(|contract| contract.domain == domain)
                .expect("job queue contract should exist")
        };

        let cleanup = lookup("maintenance_error_log_cleanup");
        assert_eq!(cleanup.queue, DEFAULT_ERROR_LOG_CLEANUP_QUEUE_NAME);
        assert!(
            cleanup
                .consumer_owner
                .contains("Rust maintenance worker candidate path")
        );
        assert_eq!(
            cleanup.rollback_target,
            "Python admin cleanup route and Python TaskIQ worker"
        );
        assert!(
            cleanup
                .dual_completion_window
                .contains("must not both delete")
        );
        assert!(cleanup.stop_line.contains("Python stop-consuming"));
        assert!(cleanup.stop_line.contains("broad admin ownership"));

        let reliable_queue = lookup("reliable_queue_scaffold");
        assert_eq!(reliable_queue.queue, "rust-reliable-queue-scaffold");
        assert!(
            reliable_queue
                .producer_owner
                .contains("adapter candidate only")
        );
        assert!(reliable_queue.rollback_target.contains(
            "current BRPOP/ListQueueBroker paths remain production rollback/current path"
        ));
        assert!(reliable_queue.stop_line.contains("does not replace TaskIQ"));
        assert!(
            reliable_queue
                .stop_line
                .contains("any broad production job runtime")
        );

        let scheduler_scaffold = lookup("scheduler_lock_scaffold");
        assert_eq!(scheduler_scaffold.queue, "rust-scheduler-lock-scaffold");
        assert!(
            scheduler_scaffold
                .producer_owner
                .contains("Python TaskIQ scheduler remains production producer")
        );
        assert_eq!(
            scheduler_scaffold.rollback_target,
            "Python TaskIQ scheduler remains current production and rollback path"
        );
        assert!(
            scheduler_scaffold
                .stop_line
                .contains("does not replace Python TaskIQ scheduler")
        );

        let scheduler_handoff = lookup("scheduler_handoff_evidence");
        assert!(
            scheduler_handoff
                .stop_line
                .contains("does not transfer scheduler ownership")
        );
        assert!(
            scheduler_handoff
                .dual_completion_window
                .contains("must prove no-dual-scheduler")
        );
        assert_eq!(
            scheduler_handoff.rollback_target,
            "Python TaskIQ scheduler remains current production and rollback path"
        );
    }
}

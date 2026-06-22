use std::net::SocketAddr;

use axum::serve;
use blackbox_api_shell::{
    ApiShellConfig, CandidateWriteConfig, build_app_state_from_config, build_router,
    run_backup_cron_scheduler, run_backup_cron_scheduler_once, run_backup_worker,
    run_export_worker, run_maintenance_error_log_cleanup_worker_claim_once,
    run_maintenance_error_log_cleanup_worker_dispose_once, run_maintenance_worker,
    run_memory_rebuild_worker, run_memory_writeback_worker, run_moments_diary_cron_scheduler,
    run_moments_diary_cron_scheduler_duplicate_probe,
    run_moments_diary_cron_scheduler_enqueue_once, run_moments_diary_cron_scheduler_preview,
    run_moments_diary_worker, run_moments_diary_worker_claim_once,
    run_moments_diary_worker_dispose_once, run_restore_worker,
};

#[tokio::main]
async fn main() {
    let config = ApiShellConfig::from_env().expect("api shell config should load");
    let candidate_config = CandidateWriteConfig::from_api_shell_config(&config)
        .expect("candidate write config should load");
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref() == Some("memory-writeback-worker") {
        run_memory_writeback_worker(&candidate_config)
            .await
            .expect("memory writeback worker should start");
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref() == Some("memory-rebuild-worker") {
        run_memory_rebuild_worker(&candidate_config)
            .await
            .expect("memory rebuild worker should start");
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref() == Some("export-worker") {
        run_export_worker(&candidate_config)
            .await
            .expect("export worker should start");
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref() == Some("backup-worker") {
        run_backup_worker(&candidate_config)
            .await
            .expect("backup worker should start");
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref() == Some("backup-cron-scheduler") {
        let summary = run_backup_cron_scheduler(&candidate_config)
            .await
            .expect("backup cron scheduler runtime should run");
        println!(
            "{}",
            serde_json::to_string_pretty(&summary)
                .expect("backup cron scheduler runtime summary should serialize")
        );
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref() == Some("backup-cron-scheduler-once") {
        let summary = run_backup_cron_scheduler_once(&candidate_config)
            .await
            .expect("backup cron scheduler should run once");
        println!(
            "{}",
            serde_json::to_string_pretty(&summary)
                .expect("backup cron scheduler summary should serialize")
        );
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref()
        == Some("moments-diary-cron-scheduler-preview")
    {
        let summary = run_moments_diary_cron_scheduler_preview(&candidate_config)
            .await
            .expect("moments/diary cron scheduler preview should run once");
        println!(
            "{}",
            serde_json::to_string_pretty(&summary)
                .expect("moments/diary cron scheduler preview summary should serialize")
        );
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref()
        == Some("moments-diary-cron-scheduler-enqueue-once")
    {
        let summary = run_moments_diary_cron_scheduler_enqueue_once(&candidate_config)
            .await
            .expect("moments/diary cron scheduler enqueue-once should run once");
        println!(
            "{}",
            serde_json::to_string_pretty(&summary)
                .expect("moments/diary cron scheduler enqueue-once summary should serialize")
        );
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref()
        == Some("moments-diary-cron-scheduler-duplicate-probe")
    {
        let summary = run_moments_diary_cron_scheduler_duplicate_probe(&candidate_config)
            .await
            .expect("moments/diary cron scheduler duplicate-probe should run once");
        println!(
            "{}",
            serde_json::to_string_pretty(&summary)
                .expect("moments/diary cron scheduler duplicate-probe summary should serialize")
        );
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref() == Some("moments-diary-cron-scheduler") {
        let summary = run_moments_diary_cron_scheduler(&candidate_config)
            .await
            .expect("moments/diary cron scheduler runtime should run");
        println!(
            "{}",
            serde_json::to_string_pretty(&summary)
                .expect("moments/diary cron scheduler runtime summary should serialize")
        );
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref()
        == Some("moments-diary-worker-claim-once")
    {
        let summary = run_moments_diary_worker_claim_once(&candidate_config)
            .await
            .expect("moments/diary worker claim-once should run once");
        println!(
            "{}",
            serde_json::to_string_pretty(&summary)
                .expect("moments/diary worker claim-once summary should serialize")
        );
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref()
        == Some("moments-diary-worker-dispose-once")
    {
        let summary = run_moments_diary_worker_dispose_once(&candidate_config)
            .await
            .expect("moments/diary worker dispose-once should run once");
        println!(
            "{}",
            serde_json::to_string_pretty(&summary)
                .expect("moments/diary worker dispose-once summary should serialize")
        );
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref() == Some("moments-diary-worker") {
        let summary = run_moments_diary_worker(&candidate_config)
            .await
            .expect("moments/diary worker runtime should run");
        println!(
            "{}",
            serde_json::to_string_pretty(&summary)
                .expect("moments/diary worker runtime summary should serialize")
        );
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref() == Some("restore-worker") {
        run_restore_worker(&candidate_config)
            .await
            .expect("restore worker should start");
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref() == Some("maintenance-worker") {
        run_maintenance_worker(&candidate_config)
            .await
            .expect("maintenance worker should start");
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref()
        == Some("maintenance-error-log-cleanup-worker-claim-once")
    {
        let summary = run_maintenance_error_log_cleanup_worker_claim_once(&candidate_config)
            .await
            .expect("maintenance error-log cleanup worker claim-once should run once");
        println!(
            "{}",
            serde_json::to_string_pretty(&summary)
                .expect("maintenance error-log cleanup worker claim-once summary should serialize")
        );
        return;
    }
    if std::env::var("BLACKBOX_RUST_ROLE").ok().as_deref()
        == Some("maintenance-error-log-cleanup-worker-dispose-once")
    {
        let summary = run_maintenance_error_log_cleanup_worker_dispose_once(&candidate_config)
            .await
            .expect("maintenance error-log cleanup worker dispose-once should run once");
        println!(
            "{}",
            serde_json::to_string_pretty(&summary).expect(
                "maintenance error-log cleanup worker dispose-once summary should serialize"
            )
        );
        return;
    }
    let app_state = build_app_state_from_config(&candidate_config)
        .expect("candidate write service should build");
    let app = build_router(app_state);
    let addr: SocketAddr = config.bind_addr.parse().expect("valid socket addr");
    let listener = tokio::net::TcpListener::bind(addr)
        .await
        .expect("listener bind should succeed");
    serve(listener, app).await.expect("server should start");
}

use std::net::SocketAddr;

use axum::serve;
use blackbox_api_shell::{
    ApiShellConfig, CandidateWriteConfig, build_app_state_from_config, build_router,
    run_backup_worker, run_export_worker, run_memory_rebuild_worker,
    run_memory_writeback_worker,
};

#[tokio::main]
async fn main() {
    let config = ApiShellConfig::from_env().expect("api shell config should load");
    let candidate_config =
        CandidateWriteConfig::from_env(config.ownership_mode.into_runtime_mode())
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
    let app_state = build_app_state_from_config(&candidate_config)
        .expect("candidate write service should build");
    let app = build_router(app_state);
    let addr: SocketAddr = config.bind_addr.parse().expect("valid socket addr");
    let listener = tokio::net::TcpListener::bind(addr)
        .await
        .expect("listener bind should succeed");
    serve(listener, app).await.expect("server should start");
}

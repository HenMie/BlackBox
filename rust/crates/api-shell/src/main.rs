use std::net::SocketAddr;

use axum::serve;
use blackbox_api_shell::{
    ApiShellConfig, BackendRuntimeConfig, build_app_state_from_config, build_production_router,
    initialize_model_catalog, spawn_model_catalog_periodic_sync,
};

#[tokio::main]
async fn main() {
    let config = ApiShellConfig::from_env().expect("API configuration should load");
    let runtime_config = BackendRuntimeConfig::from_api_shell_config(&config)
        .expect("Rust runtime configuration should load");
    let app_state =
        build_app_state_from_config(&runtime_config).expect("Rust application state should build");
    let db_pool = app_state
        .db_pool
        .clone()
        .expect("API model catalog requires a database pool");
    let recovered = blackbox_api_shell::public_api::run_journal::recover_abandoned_runs(&db_pool)
        .await
        .expect("interrupted chat runs must be reconciled before accepting requests");
    if recovered > 0 {
        eprintln!("recovered {recovered} interrupted chat runs");
    }
    initialize_model_catalog(&db_pool)
        .await
        .expect("model catalog startup sync should succeed or have a usable snapshot");
    spawn_model_catalog_periodic_sync(db_pool);

    let app = build_production_router(app_state);
    let addr: SocketAddr = config.bind_addr.parse().expect("valid socket address");
    let listener = tokio::net::TcpListener::bind(addr)
        .await
        .expect("listener bind should succeed");
    serve(listener, app).await.expect("API server should start");
}

use std::net::SocketAddr;

use axum::serve;
use blackbox_api_shell::{ApiShellConfig, AppState, build_router};

#[tokio::main]
async fn main() {
    let config = ApiShellConfig::from_env().expect("api shell config should load");
    let app = build_router(AppState {
        ownership_mode: config.ownership_mode.into_runtime_mode(),
    });
    let addr: SocketAddr = config.bind_addr.parse().expect("valid socket addr");
    let listener = tokio::net::TcpListener::bind(addr)
        .await
        .expect("listener bind should succeed");
    serve(listener, app).await.expect("server should start");
}

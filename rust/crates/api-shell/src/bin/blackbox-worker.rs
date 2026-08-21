use blackbox_api_shell::{
    ApiShellConfig, BackendRuntimeConfig, run_backup_worker, run_diary_worker, run_export_worker,
    run_maintenance_worker, run_moments_worker, run_restore_worker,
};
use tokio::task::JoinSet;

#[tokio::main]
async fn main() {
    let kind = std::env::var("BLACKBOX_WORKER_KIND").unwrap_or_else(|_| "all".to_string());
    let config = ApiShellConfig::from_env().expect("worker configuration should load");
    let runtime_config = BackendRuntimeConfig::from_api_shell_config(&config)
        .expect("Rust runtime configuration should load");

    match kind.as_str() {
        "export" => run_export_worker(&runtime_config)
            .await
            .expect("export worker should run"),
        "backup" => run_backup_worker(&runtime_config)
            .await
            .expect("backup worker should run"),
        "restore" => run_restore_worker(&runtime_config)
            .await
            .expect("restore worker should run"),
        "maintenance" => run_maintenance_worker(&runtime_config)
            .await
            .expect("maintenance worker should run"),
        "moments" => run_moments_worker(&runtime_config)
            .await
            .expect("moments worker should run"),
        "diary" => run_diary_worker(&runtime_config)
            .await
            .expect("diary worker should run"),
        "all" => run_all(runtime_config).await,
        _ => panic!(
            "unsupported BLACKBOX_WORKER_KIND: {kind}; expected all, export, backup, restore, maintenance, moments, or diary"
        ),
    }
}

async fn run_all(config: BackendRuntimeConfig) {
    let mut workers = JoinSet::new();

    let export = config.clone();
    workers.spawn(async move { run_export_worker(&export).await.map(|_| ()) });
    let backup = config.clone();
    workers.spawn(async move { run_backup_worker(&backup).await.map(|_| ()) });
    let restore = config.clone();
    workers.spawn(async move { run_restore_worker(&restore).await.map(|_| ()) });
    let maintenance = config.clone();
    workers.spawn(async move { run_maintenance_worker(&maintenance).await.map(|_| ()) });
    let moments = config.clone();
    workers.spawn(async move { run_moments_worker(&moments).await });
    workers.spawn(async move { run_diary_worker(&config).await });

    match workers.join_next().await {
        Some(Ok(Ok(()))) => panic!("worker exited unexpectedly"),
        Some(Ok(Err(error))) => panic!("worker failed: {error}"),
        Some(Err(error)) => panic!("worker task failed: {error}"),
        None => panic!("worker set is empty"),
    }
}

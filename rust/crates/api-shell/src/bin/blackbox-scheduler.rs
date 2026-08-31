use blackbox_api_shell::{
    ApiShellConfig, BackendRuntimeConfig, run_auth_session_cleanup_scheduler,
    run_backup_cron_scheduler, run_moments_diary_cron_scheduler,
};
use tokio::task::JoinSet;

#[tokio::main]
async fn main() {
    let kind = std::env::var("BLACKBOX_SCHEDULER_KIND").unwrap_or_else(|_| "all".to_string());
    let config = ApiShellConfig::from_env().expect("scheduler configuration should load");
    let runtime_config = BackendRuntimeConfig::from_api_shell_config(&config)
        .expect("Rust runtime configuration should load");

    match kind.as_str() {
        "backup" => {
            run_backup_cron_scheduler(&runtime_config)
                .await
                .expect("backup scheduler should run");
        }
        "social" => {
            run_moments_diary_cron_scheduler(&runtime_config)
                .await
                .expect("social scheduler should run");
        }
        "auth" => {
            run_auth_session_cleanup_scheduler(&runtime_config)
                .await
                .expect("auth cleanup scheduler should run");
        }
        "all" => run_all(runtime_config).await,
        _ => panic!(
            "unsupported BLACKBOX_SCHEDULER_KIND: {kind}; expected all, backup, social, or auth"
        ),
    }
}

async fn run_all(config: BackendRuntimeConfig) {
    let mut schedulers = JoinSet::new();
    let backup = config.clone();
    let auth = config.clone();
    schedulers.spawn(async move { run_backup_cron_scheduler(&backup).await.map(|_| ()) });
    schedulers.spawn(async move { run_moments_diary_cron_scheduler(&config).await.map(|_| ()) });
    schedulers.spawn(async move { run_auth_session_cleanup_scheduler(&auth).await });

    match schedulers.join_next().await {
        Some(Ok(Ok(()))) => panic!("scheduler exited unexpectedly"),
        Some(Ok(Err(error))) => panic!("scheduler failed: {error}"),
        Some(Err(error)) => panic!("scheduler task failed: {error}"),
        None => panic!("scheduler set is empty"),
    }
}

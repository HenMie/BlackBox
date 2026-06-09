use std::{
    fs,
    path::{Path, PathBuf},
    sync::Arc,
};

use async_trait::async_trait;
use chrono::{DateTime, SecondsFormat, Utc};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sqlx::{PgPool, Row};
use thiserror::Error;
use uuid::Uuid;

use crate::AsyncJobBackupStatusJobContract;

const SUPPORTED_PUBLIC_JOB_TYPES: [&str; 4] = ["backup", "export", "restore", "import"];

fn export_file_exists_no_follow(path: &Path) -> bool {
    let Some(parent) = path.parent() else {
        return false;
    };
    let Some(export_parent) = parent.parent() else {
        return false;
    };
    let Some(storage_root) = export_parent.parent() else {
        return false;
    };
    if !fs::symlink_metadata(storage_root).is_ok_and(|metadata| metadata.file_type().is_dir()) {
        return false;
    }
    if !fs::symlink_metadata(export_parent).is_ok_and(|metadata| metadata.file_type().is_dir()) {
        return false;
    }
    if !fs::symlink_metadata(parent).is_ok_and(|metadata| metadata.file_type().is_dir()) {
        return false;
    }
    fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_file())
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AsyncJobBackupStatusMaterializeRequest {
    pub job: AsyncJobBackupStatusJobContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AsyncJobBackupStatusLookupRequest {
    pub user_id: Uuid,
    pub job_id: Uuid,
}

#[derive(Debug, Error)]
pub enum AsyncJobBackupStatusLookupError {
    #[error("Async Job not found")]
    NotFound,
    #[error(transparent)]
    Database(#[from] sqlx::Error),
}

#[async_trait]
pub trait AsyncJobBackupStatusLookupPort: Send + Sync {
    async fn load_backup_job_status(
        &self,
        request: &AsyncJobBackupStatusLookupRequest,
    ) -> Result<AsyncJobBackupStatusJobContract, AsyncJobBackupStatusLookupError>;
}

#[derive(Debug, Clone)]
pub struct SqlxAsyncJobBackupStatusLookupService {
    pool: PgPool,
    storage_root: PathBuf,
}

impl SqlxAsyncJobBackupStatusLookupService {
    pub fn new(pool: PgPool, storage_root: PathBuf) -> Self {
        Self { pool, storage_root }
    }

    fn export_file_path(&self, user_id: Uuid, job_id: Uuid) -> PathBuf {
        self.storage_root
            .join("exports")
            .join(user_id.to_string())
            .join(format!("{job_id}.tar.gz"))
    }

    fn row_to_job_contract(
        &self,
        row: sqlx::postgres::PgRow,
        user_id: Uuid,
    ) -> AsyncJobBackupStatusJobContract {
        let job_id = row.get::<Uuid, _>("id");
        let job_type = row.get::<String, _>("job_type");
        let created_at = row
            .get::<DateTime<Utc>, _>("created_at")
            .to_rfc3339_opts(SecondsFormat::Secs, true);
        let updated_at = row
            .get::<Option<DateTime<Utc>>, _>("updated_at")
            .unwrap_or_else(|| row.get::<DateTime<Utc>, _>("created_at"))
            .to_rfc3339_opts(SecondsFormat::Secs, true);

        AsyncJobBackupStatusJobContract {
            id: job_id.to_string(),
            job_type: job_type.clone(),
            status: row.get::<String, _>("status"),
            result: row.get::<Option<Value>, _>("result").unwrap_or(Value::Null),
            error_message: row.get::<Option<String>, _>("error_message"),
            created_at,
            updated_at,
            export_file_exists: job_type == "export"
                && export_file_exists_no_follow(&self.export_file_path(user_id, job_id)),
        }
    }
}

#[async_trait]
impl AsyncJobBackupStatusLookupPort for SqlxAsyncJobBackupStatusLookupService {
    async fn load_backup_job_status(
        &self,
        request: &AsyncJobBackupStatusLookupRequest,
    ) -> Result<AsyncJobBackupStatusJobContract, AsyncJobBackupStatusLookupError> {
        let row = sqlx::query(
            "SELECT id, job_type, status, result, error_message, created_at, updated_at
             FROM async_jobs
             WHERE id = $1
               AND user_id = $2
               AND job_type = ANY($3)
             LIMIT 1",
        )
        .bind(request.job_id)
        .bind(request.user_id)
        .bind(SUPPORTED_PUBLIC_JOB_TYPES.to_vec())
        .fetch_optional(&self.pool)
        .await?
        .ok_or(AsyncJobBackupStatusLookupError::NotFound)?;

        Ok(self.row_to_job_contract(row, request.user_id))
    }
}

pub fn build_async_job_backup_status_lookup_service(
    database_url: &str,
    storage_path: &str,
) -> Result<Arc<dyn AsyncJobBackupStatusLookupPort>, AsyncJobBackupStatusLookupError> {
    let pool = sqlx::postgres::PgPoolOptions::new().connect_lazy(database_url)?;
    Ok(Arc::new(SqlxAsyncJobBackupStatusLookupService::new(
        pool,
        PathBuf::from(storage_path),
    )))
}

#[cfg(test)]
mod tests {
    use std::{env, fs};

    use uuid::Uuid;

    use super::{SUPPORTED_PUBLIC_JOB_TYPES, export_file_exists_no_follow};

    #[test]
    fn supported_public_job_types_include_backup() {
        assert_eq!(
            SUPPORTED_PUBLIC_JOB_TYPES,
            ["backup", "export", "restore", "import"]
        );
    }

    #[test]
    fn export_file_exists_no_follow_reports_regular_file_only() {
        let root = env::temp_dir().join(format!(
            "blackbox-backup-status-export-file-exists-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&root).expect("temp root should be creatable");
        let regular = root.join("regular.tar.gz");
        fs::write(&regular, b"export").expect("regular export should be writable");
        let directory = root.join("directory.tar.gz");
        fs::create_dir_all(&directory).expect("directory-shaped export should be creatable");

        assert!(export_file_exists_no_follow(&regular));
        assert!(!export_file_exists_no_follow(&directory));
        assert!(!export_file_exists_no_follow(&root.join("missing.tar.gz")));

        fs::remove_dir_all(root).expect("temp root should be removable");
    }

    #[test]
    #[cfg(unix)]
    fn export_file_exists_no_follow_rejects_symlinked_leaf() {
        let root = env::temp_dir().join(format!(
            "blackbox-backup-status-export-file-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_root = env::temp_dir().join(format!(
            "blackbox-backup-status-export-file-symlink-target-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&root).expect("temp root should be creatable");
        fs::create_dir_all(&outside_root).expect("outside root should be creatable");
        let outside_export = outside_root.join("outside.tar.gz");
        fs::write(&outside_export, b"outside-export").expect("outside export should be writable");
        let symlink_export = root.join("export.tar.gz");
        std::os::unix::fs::symlink(&outside_export, &symlink_export)
            .expect("export symlink should be creatable");

        assert!(!export_file_exists_no_follow(&symlink_export));
        assert!(
            fs::symlink_metadata(&symlink_export)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "existence probe must not replace or follow symlinked export leaves"
        );
        assert!(outside_export.exists());

        fs::remove_dir_all(root).expect("temp root should be removable");
        fs::remove_dir_all(outside_root).expect("outside root should be removable");
    }

    #[test]
    #[cfg(unix)]
    fn export_file_exists_no_follow_rejects_symlinked_export_parent() {
        let root = env::temp_dir().join(format!(
            "blackbox-backup-status-export-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_root = env::temp_dir().join(format!(
            "blackbox-backup-status-export-parent-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::new_v4();
        let job_id = Uuid::new_v4();
        let outside_export_dir = outside_root.join(user_id.to_string());
        fs::create_dir_all(&root).expect("temp root should be creatable");
        fs::create_dir_all(&outside_export_dir).expect("outside export dir should be creatable");
        let outside_export = outside_export_dir.join(format!("{job_id}.tar.gz"));
        fs::write(&outside_export, b"outside-export").expect("outside export should be writable");
        let exports_parent = root.join("exports");
        std::os::unix::fs::symlink(&outside_root, &exports_parent)
            .expect("exports parent symlink should be creatable");
        let export_path = exports_parent
            .join(user_id.to_string())
            .join(format!("{job_id}.tar.gz"));

        assert!(!export_file_exists_no_follow(&export_path));
        assert!(
            fs::symlink_metadata(&exports_parent)
                .expect("exports parent symlink should remain")
                .file_type()
                .is_symlink(),
            "existence probe must not replace or follow symlinked export parents"
        );
        assert!(outside_export.exists());

        fs::remove_dir_all(root).expect("temp root should be removable");
        fs::remove_dir_all(outside_root).expect("outside root should be removable");
    }

    #[test]
    #[cfg(unix)]
    fn export_file_exists_no_follow_rejects_symlinked_user_export_dir() {
        let root = env::temp_dir().join(format!(
            "blackbox-backup-status-export-user-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_root = env::temp_dir().join(format!(
            "blackbox-backup-status-export-user-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::new_v4();
        let job_id = Uuid::new_v4();
        let export_parent = root.join("exports");
        let user_export_dir = export_parent.join(user_id.to_string());
        fs::create_dir_all(&export_parent).expect("export parent should be creatable");
        fs::create_dir_all(&outside_root).expect("outside root should be creatable");
        let outside_export = outside_root.join(format!("{job_id}.tar.gz"));
        fs::write(&outside_export, b"outside-export").expect("outside export should be writable");
        std::os::unix::fs::symlink(&outside_root, &user_export_dir)
            .expect("user export dir symlink should be creatable");
        let export_path = user_export_dir.join(format!("{job_id}.tar.gz"));

        assert!(!export_file_exists_no_follow(&export_path));
        assert!(
            fs::symlink_metadata(&user_export_dir)
                .expect("user export dir symlink should remain")
                .file_type()
                .is_symlink(),
            "existence probe must not replace or follow symlinked user export dirs"
        );
        assert!(outside_export.exists());

        fs::remove_dir_all(root).expect("temp root should be removable");
        fs::remove_dir_all(outside_root).expect("outside root should be removable");
    }

    #[test]
    #[cfg(unix)]
    fn export_file_exists_no_follow_rejects_symlinked_storage_root() {
        let storage_root = env::temp_dir().join(format!(
            "blackbox-backup-status-root-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_root = env::temp_dir().join(format!(
            "blackbox-backup-status-root-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::new_v4();
        let job_id = Uuid::new_v4();
        let outside_export_dir = outside_root.join("exports").join(user_id.to_string());
        fs::create_dir_all(&storage_root).expect("temp storage root should be creatable");
        fs::create_dir_all(&outside_export_dir).expect("outside export dir should be creatable");
        let outside_export = outside_export_dir.join(format!("{job_id}.tar.gz"));
        fs::write(&outside_export, b"outside-export").expect("outside export should be writable");
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removable");
        std::os::unix::fs::symlink(&outside_root, &storage_root)
            .expect("storage root symlink should be creatable");
        let export_path = storage_root
            .join("exports")
            .join(user_id.to_string())
            .join(format!("{job_id}.tar.gz"));

        assert!(!export_file_exists_no_follow(&export_path));
        assert!(
            fs::symlink_metadata(&storage_root)
                .expect("storage root symlink should remain")
                .file_type()
                .is_symlink(),
            "existence probe must not replace or follow a symlinked storage root"
        );
        assert!(outside_export.exists());

        fs::remove_file(storage_root).expect("storage root symlink should be removable");
        fs::remove_dir_all(outside_root).expect("outside root should be removable");
    }
}

use blackbox_runtime_kernel::DomainError;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum PasswordError {
    #[error(transparent)]
    Domain(#[from] DomainError),
    #[error("bcrypt error: {0}")]
    Bcrypt(#[from] bcrypt::BcryptError),
}

pub fn hash_password(password: &str, rounds: u32) -> Result<String, PasswordError> {
    let cost: u32 = rounds.clamp(4, 31);
    bcrypt::hash(password, cost).map_err(PasswordError::from)
}

pub fn verify_password(plain: &str, hashed: &str) -> Result<bool, PasswordError> {
    bcrypt::verify(plain, hashed).map_err(PasswordError::from)
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{hash_password, verify_password};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn hashes_use_bcrypt_prefix() {
        let hashed = hash_password("secret123", 12).expect("hash should succeed");
        assert!(hashed.starts_with("$2b$") || hashed.starts_with("$2a$"));
    }

    #[test]
    fn same_password_hashes_differ_but_verify() {
        let h1 = hash_password("same", 12).expect("hash should succeed");
        let h2 = hash_password("same", 12).expect("hash should succeed");
        assert_ne!(h1, h2);
        assert!(verify_password("same", &h1).expect("verify should succeed"));
        assert!(verify_password("same", &h2).expect("verify should succeed"));
    }

    #[test]
    fn password_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("auth_compat_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        let hashed = hash_password("secret123", 12).expect("hash should succeed");
        let prefixes = json["bcrypt_prefixes"]
            .as_array()
            .expect("bcrypt_prefixes should be an array");
        assert!(prefixes.iter().any(|prefix| {
            hashed.starts_with(prefix.as_str().expect("prefix should be string"))
        }));
        assert!(verify_password("secret123", &hashed).expect("verify should succeed"));
    }
}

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
    use super::{hash_password, verify_password};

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
}

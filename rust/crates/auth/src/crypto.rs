use aes_gcm::{
    Aes256Gcm, Nonce,
    aead::{Aead, KeyInit},
};
use base64::{Engine, engine::general_purpose::STANDARD};
use rand::Rng;
use thiserror::Error;

const NONCE_SIZE: usize = 12;

#[derive(Debug, Error)]
pub enum AuthCryptoError {
    #[error("encryption key must decode to exactly 32 bytes (AES-256)")]
    InvalidKeyLength,
    #[error("base64 decode failed: {0}")]
    Base64(#[from] base64::DecodeError),
    #[error("aes-gcm operation failed")]
    Crypto,
    #[error("ciphertext is too short")]
    ShortCiphertext,
}

fn decode_key(encryption_key_b64: &str) -> Result<[u8; 32], AuthCryptoError> {
    let raw = STANDARD.decode(encryption_key_b64)?;
    raw.try_into()
        .map_err(|_| AuthCryptoError::InvalidKeyLength)
}

pub fn validate_encryption_key(encryption_key_b64: &str) -> Result<(), AuthCryptoError> {
    decode_key(encryption_key_b64).map(|_| ())
}

pub fn encrypt_api_key(
    plaintext: &str,
    encryption_key_b64: &str,
) -> Result<String, AuthCryptoError> {
    let key = decode_key(encryption_key_b64)?;
    let cipher = Aes256Gcm::new((&key).into());
    let nonce_bytes: [u8; NONCE_SIZE] = rand::rng().random();
    let nonce = Nonce::from_slice(&nonce_bytes);
    let ciphertext = cipher
        .encrypt(nonce, plaintext.as_bytes())
        .map_err(|_| AuthCryptoError::Crypto)?;
    let mut combined = nonce_bytes.to_vec();
    combined.extend(ciphertext);
    Ok(STANDARD.encode(combined))
}

pub fn decrypt_api_key(
    encrypted: &str,
    encryption_key_b64: &str,
) -> Result<String, AuthCryptoError> {
    let key = decode_key(encryption_key_b64)?;
    let raw = STANDARD.decode(encrypted)?;
    if raw.len() <= NONCE_SIZE {
        return Err(AuthCryptoError::ShortCiphertext);
    }
    let (nonce_bytes, ciphertext) = raw.split_at(NONCE_SIZE);
    let cipher = Aes256Gcm::new((&key).into());
    let plaintext = cipher
        .decrypt(Nonce::from_slice(nonce_bytes), ciphertext)
        .map_err(|_| AuthCryptoError::Crypto)?;
    Ok(String::from_utf8_lossy(&plaintext).into_owned())
}

pub fn key_hint(api_key: &str) -> String {
    if api_key.chars().count() <= 8 {
        return "****".to_string();
    }
    let prefix: String = api_key.chars().take(4).collect();
    let suffix: String = api_key
        .chars()
        .rev()
        .take(4)
        .collect::<String>()
        .chars()
        .rev()
        .collect();
    format!("{prefix}...{suffix}")
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{decrypt_api_key, encrypt_api_key, key_hint};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn aes_gcm_roundtrip_matches_python_contract() {
        let raw = fs::read_to_string(fixture_path("auth_compat_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        let key = json["encryption_key_b64"]
            .as_str()
            .expect("key should be string");
        let plaintext = json["aes_roundtrip_plaintext"]
            .as_str()
            .expect("plaintext should be string");
        let encrypted = encrypt_api_key(plaintext, key).expect("encrypt should succeed");
        let decrypted = decrypt_api_key(&encrypted, key).expect("decrypt should succeed");
        assert_eq!(decrypted, plaintext);
    }

    #[test]
    fn key_hint_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("auth_compat_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        let cases = json["key_hints"]
            .as_array()
            .expect("key_hints should be an array");
        for case in cases {
            let input = case["api_key"].as_str().expect("api_key should be string");
            let expected = case["expected_hint"]
                .as_str()
                .expect("expected_hint should be string");
            assert_eq!(key_hint(input), expected);
        }
    }
}

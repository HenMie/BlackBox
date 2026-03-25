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
    use super::{decrypt_api_key, encrypt_api_key, key_hint};

    const KEY: &str = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=";

    #[test]
    fn aes_gcm_roundtrip_matches_python_contract() {
        let encrypted = encrypt_api_key("sk-secret", KEY).expect("encrypt should succeed");
        let decrypted = decrypt_api_key(&encrypted, KEY).expect("decrypt should succeed");
        assert_eq!(decrypted, "sk-secret");
    }

    #[test]
    fn short_keys_show_masked_hint() {
        assert_eq!(key_hint("short"), "****");
        assert_eq!(key_hint("sk-test-1234"), "sk-t...1234");
    }
}

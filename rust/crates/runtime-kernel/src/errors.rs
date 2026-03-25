use thiserror::Error;

#[derive(Debug, Error)]
pub enum ConfigError {
    #[error("missing required setting: {0}")]
    MissingSetting(&'static str),
    #[error("invalid configuration: {0}")]
    Invalid(&'static str),
}

#[derive(Debug, Error)]
pub enum DomainError {
    #[error("unsupported provider: {0}")]
    UnsupportedProvider(String),
    #[error("invalid input: {0}")]
    InvalidInput(String),
    #[error("auth parity violation: {0}")]
    AuthParity(String),
    #[error("ownership gate violation: {0}")]
    OwnershipGate(String),
}

pub mod errors;
pub mod shadow;

pub use errors::{ConfigError, DomainError};
pub use shadow::{OwnershipGate, RuntimeMode};

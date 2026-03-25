use blackbox_runtime_kernel::{ConfigError, RuntimeMode};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RuntimeOwnershipMode {
    Shadow,
    ReadOnlyParity,
}

impl RuntimeOwnershipMode {
    pub const fn into_runtime_mode(self) -> RuntimeMode {
        match self {
            Self::Shadow => RuntimeMode::Shadow,
            Self::ReadOnlyParity => RuntimeMode::ReadOnlyParity,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ApiShellConfig {
    pub bind_addr: String,
    pub ownership_mode: RuntimeOwnershipMode,
}

impl ApiShellConfig {
    pub fn from_parts(
        bind_addr: Option<&str>,
        runtime_mode: Option<&str>,
    ) -> Result<Self, ConfigError> {
        let bind_addr = bind_addr
            .map(str::to_owned)
            .unwrap_or_else(|| "127.0.0.1:8080".to_string());
        let ownership_mode = match runtime_mode
            .unwrap_or("shadow")
            .to_ascii_lowercase()
            .as_str()
        {
            "shadow" => RuntimeOwnershipMode::Shadow,
            "read_only_parity" => RuntimeOwnershipMode::ReadOnlyParity,
            _ => {
                return Err(ConfigError::Invalid(
                    "RUST_RUNTIME_MODE must be shadow or read_only_parity",
                ));
            }
        };
        Ok(Self {
            bind_addr,
            ownership_mode,
        })
    }

    pub fn from_env() -> Result<Self, ConfigError> {
        let bind_addr = std::env::var("RUST_API_BIND_ADDR").ok();
        let runtime_mode = std::env::var("RUST_RUNTIME_MODE").ok();
        Self::from_parts(bind_addr.as_deref(), runtime_mode.as_deref())
    }
}

#[cfg(test)]
mod tests {
    use super::{ApiShellConfig, RuntimeOwnershipMode};

    #[test]
    fn defaults_to_shadow_mode() {
        let config = ApiShellConfig::from_parts(None, None).expect("config should load");
        assert_eq!(config.bind_addr, "127.0.0.1:8080");
        assert_eq!(config.ownership_mode, RuntimeOwnershipMode::Shadow);
    }

    #[test]
    fn accepts_read_only_parity_mode() {
        let config = ApiShellConfig::from_parts(None, Some("read_only_parity"))
            .expect("config should load");
        assert_eq!(config.ownership_mode, RuntimeOwnershipMode::ReadOnlyParity);
    }
}

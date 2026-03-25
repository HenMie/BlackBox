use crate::DomainError;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RuntimeMode {
    Shadow,
    ReadOnlyParity,
}

impl RuntimeMode {
    pub const ALL: [Self; 2] = [Self::Shadow, Self::ReadOnlyParity];

    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Shadow => "shadow",
            Self::ReadOnlyParity => "read_only_parity",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct OwnershipGate {
    mode: RuntimeMode,
}

impl OwnershipGate {
    pub const fn new(mode: RuntimeMode) -> Self {
        Self { mode }
    }

    pub const fn mode(&self) -> RuntimeMode {
        self.mode
    }

    pub fn forbid_production_write(&self, operation: &str) -> Result<(), DomainError> {
        Err(DomainError::OwnershipGate(format!(
            "{operation} is not allowed while runtime mode is {:?}",
            self.mode
        )))
    }
}

#[cfg(test)]
mod tests {
    use super::{OwnershipGate, RuntimeMode};

    #[test]
    fn gate_rejects_write_operations() {
        let gate = OwnershipGate::new(RuntimeMode::Shadow);
        let err = gate
            .forbid_production_write("chat message write")
            .expect_err("shadow mode must reject write ownership");
        assert!(
            err.to_string()
                .contains("chat message write is not allowed")
        );
    }
}

use std::env;

use blackbox_api_shell::runtime_job_queue_contracts;

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

fn usage() -> &'static str {
    "usage:
  runtime_job_queue_contracts_probe [--compact]"
}

fn materialize_runtime_job_queue_contracts_json(pretty: bool) -> Result<String, serde_json::Error> {
    let contracts = runtime_job_queue_contracts();
    if pretty {
        serde_json::to_string_pretty(&contracts)
    } else {
        serde_json::to_string(&contracts)
    }
}

fn main() -> Result<(), DynError> {
    let mut pretty = true;
    for arg in env::args().skip(1) {
        match arg.as_str() {
            "--compact" => pretty = false,
            "-h" | "--help" => {
                eprintln!("{}", usage());
                return Ok(());
            }
            _ => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
        }
    }

    println!("{}", materialize_runtime_job_queue_contracts_json(pretty)?);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::materialize_runtime_job_queue_contracts_json;
    use blackbox_api_shell::{RuntimeJobQueueContracts, runtime_job_queue_contracts};

    #[test]
    fn probe_json_round_trips_to_runtime_job_queue_contracts() {
        let json = materialize_runtime_job_queue_contracts_json(true)
            .expect("probe output should serialize");
        let contracts: RuntimeJobQueueContracts =
            serde_json::from_str(&json).expect("probe output should parse");

        assert_eq!(contracts, runtime_job_queue_contracts());
        assert!(json.contains("reliable_queue_scaffold"));
        assert!(json.contains("scheduler_lock_scaffold"));
    }

    #[test]
    fn compact_probe_output_remains_parseable() {
        let json = materialize_runtime_job_queue_contracts_json(false)
            .expect("compact probe output should serialize");
        let contracts: RuntimeJobQueueContracts =
            serde_json::from_str(&json).expect("compact output should parse");

        assert_eq!(contracts, runtime_job_queue_contracts());
    }
}

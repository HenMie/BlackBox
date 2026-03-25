# Rust parity truth-source corpus scaffolding

This lane owns only:
- `backend/tests/contracts/**`
- `backend/tests/fixtures/rust_parity/**`

Purpose:
- version the Python truth-source corpus that Rust shadow/replay must match
- keep parity scaffolding executable from the existing Python test harness

Covered domains:
- chat SSE event catalog + happy-path transcript scaffold
- memory retrieve filtering / formatting contract
- provider validation outcome contract
- AsyncJob status-transition / public response contract

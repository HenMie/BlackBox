import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ERROR_REPORT_CONTRACTS = json.loads((FIXTURES_DIR / "error_report_contracts.json").read_text())


def test_error_report_contracts_lock_frontend_create_shape_and_success_response():
    assert ERROR_REPORT_CONTRACTS["create_request"] == {
        "level": "warning",
        "message": "frontend failure",
        "stack_trace": "Error: boom\n    at ChatInput",
        "path": "/chat",
        "context": {"component": "ChatInput", "action": "send"},
    }
    assert ERROR_REPORT_CONTRACTS["default_create_request"] == {
        "level": "error",
        "message": "frontend failure",
        "stack_trace": None,
        "path": None,
        "context": None,
    }
    assert ERROR_REPORT_CONTRACTS["success"] == {
        "status_code": 201,
        "response": {"status": "reported"},
        "request_id_header": "x-request-id",
    }


def test_error_report_contracts_lock_constraints_and_persistence_boundary():
    assert ERROR_REPORT_CONTRACTS["constraints"] == {
        "default_level": "error",
        "allowed_levels": ["debug", "info", "warning", "error", "critical"],
        "message_max_length": 2000,
        "stack_trace_max_length": 10000,
        "path_max_length": 500,
        "user_agent_max_length": 500,
        "request_id_max_length": 36,
        "ip_address_max_length": 45,
        "context_must_be_object": True,
    }
    assert ERROR_REPORT_CONTRACTS["persistence"] == {
        "source": "frontend",
        "method": None,
        "status_code": None,
        "user_id_source": "authenticated user",
        "cleanup_owner": "Python cleanup_error_logs_task worker remains separate",
    }


def test_error_report_contracts_remain_exact_match_create_not_broad_cutover():
    stop_line = ERROR_REPORT_CONTRACTS["stop_line"]
    assert "existing exact-match frontend create exception only" in stop_line
    assert "do not migrate long-tail CRUD" in stop_line
    assert "broad /api cutover" in stop_line
    assert "Python retirement" in stop_line
    assert "cleanup task remains a boundary marker" in stop_line

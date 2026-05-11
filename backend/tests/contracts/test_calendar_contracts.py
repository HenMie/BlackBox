import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CALENDAR_CONTRACTS = json.loads((FIXTURES_DIR / "calendar_contracts.json").read_text())


def test_calendar_contracts_lock_month_response_shape_and_leap_day_rule():
    month = CALENDAR_CONTRACTS["month_response"]
    assert month["year"] == 2026
    assert month["month"] == 2
    assert [item["type"] for item in month["items"]] == ["festival", "anniversary"]
    assert month["items"][1] == {
        "type": "anniversary",
        "code": "anniversary:00000000-0000-0000-0000-000000000301",
        "title": "相识纪念",
        "date": "2026-02-14",
        "note": "一起看电影",
        "is_lunar": None,
    }

    assert CALENDAR_CONTRACTS["leap_day_occurrence"] == {
        "source_date": "2024-02-29",
        "target_year": 2025,
        "occurrence_date": "2025-02-28",
    }


def test_calendar_contracts_remain_parity_prep_not_route_ownership():
    stop_line = CALENDAR_CONTRACTS["stop_line"]
    assert "narrow anniversary-write hybrid exception" in stop_line
    assert "migrates anniversary MemoryEvent create/update/delete writes only" in stop_line
    assert "does not migrate full production /api/v1/calendar route-family traffic" in stop_line
    assert "month/festival reads" in stop_line
    assert "festival calculation ownership" in stop_line
    assert "stickers production route ownership" in stop_line
    assert "broad /api cutover" in stop_line
    assert "Python retirement" in stop_line

"""Tests for the token usage router."""

from unittest.mock import AsyncMock, patch

import pytest

from tests.conftest import USER_ID


@pytest.mark.asyncio
async def test_token_history(client, mock_db):
    """GET /api/v1/usage/tokens/history returns usage entries."""
    with patch("app.routers.token_usage.get_usage_history", new_callable=AsyncMock) as mock_history:
        mock_history.return_value = []

        resp = await client.get("/api/v1/usage/tokens/history")

    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_token_history_with_params(client, mock_db):
    """GET /api/v1/usage/tokens/history with date filters."""
    with patch("app.routers.token_usage.get_usage_history", new_callable=AsyncMock) as mock_history:
        mock_history.return_value = []

        resp = await client.get("/api/v1/usage/tokens/history", params={
            "from_date": "2026-02-01",
            "to_date": "2026-02-09",
            "limit": 50,
            "offset": 0,
        })

    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_token_summary(client, mock_db):
    """GET /api/v1/usage/tokens/summary returns daily summaries."""
    with patch("app.routers.token_usage.get_usage_summary", new_callable=AsyncMock) as mock_summary:
        mock_summary.return_value = []

        resp = await client.get("/api/v1/usage/tokens/summary")

    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_trigger_aggregate(client, mock_db):
    """POST /api/v1/usage/tokens/aggregate triggers aggregation."""
    with patch("app.routers.token_usage.aggregate_daily", new_callable=AsyncMock) as mock_agg:
        mock_agg.return_value = 5

        resp = await client.post("/api/v1/usage/tokens/aggregate")

    assert resp.status_code == 200
    data = resp.json()
    assert data["rows_aggregated"] == 5

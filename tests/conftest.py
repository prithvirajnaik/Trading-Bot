"""
tests/conftest.py
-----------------
Shared pytest fixtures used across all test modules.

Fixtures here are auto-discovered by pytest and injected wherever their name
matches a test-function parameter — no explicit imports needed.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from bot.logging_config import setup_logging

# ── Bootstrap logging once for the whole test session ─────────────────────────
# Keeps logs/trading.log available during tests without polluting stdout.
setup_logging()


# ── Reusable Binance API response stubs ───────────────────────────────────────


@pytest.fixture()
def market_order_response() -> dict:
    """Minimal Binance MARKET order response fixture."""
    return {
        "orderId": 123456789,
        "clientOrderId": "testClientId001",
        "symbol": "BTCUSDT",
        "status": "FILLED",
        "side": "BUY",
        "type": "MARKET",
        "origQty": "0.001",
        "executedQty": "0.001",
        "avgPrice": "104250.50",
        "price": "0",
        "timeInForce": "GTC",
        "updateTime": 1716162131000,
    }


@pytest.fixture()
def limit_order_response() -> dict:
    """Minimal Binance LIMIT order response fixture."""
    return {
        "orderId": 987654321,
        "clientOrderId": "testClientId002",
        "symbol": "BTCUSDT",
        "status": "NEW",
        "side": "SELL",
        "type": "LIMIT",
        "origQty": "0.001",
        "executedQty": "0.000",
        "avgPrice": "0",
        "price": "95000.00",
        "timeInForce": "GTC",
        "updateTime": 1716162200000,
    }


@pytest.fixture()
def mock_binance_client(market_order_response):
    """
    A MagicMock that mimics a fully initialised BinanceFuturesClient.

    Patches:
    - futures_ping     → returns {}
    - futures_time     → returns a server time ~0 ms ahead of now
    - futures_create_order → returns market_order_response by default
    """
    mock = MagicMock()
    mock.futures_ping.return_value = {}
    mock.futures_time.return_value = {"serverTime": 1716162131000}
    mock.futures_create_order.return_value = market_order_response
    mock.timestamp_offset = 0
    return mock


@pytest.fixture()
def patched_client(mock_binance_client):
    """
    Patch ``binance.client.Client`` so BinanceFuturesClient.__init__ never
    opens a real network connection, and inject a working .env.
    """
    with (
        patch("bot.client.Client", return_value=mock_binance_client),
        patch.dict(
            "os.environ",
            {
                "BINANCE_API_KEY": "fake_api_key_for_tests",
                "BINANCE_API_SECRET": "fake_api_secret_for_tests",
            },
        ),
    ):
        from bot.client import BinanceFuturesClient

        yield BinanceFuturesClient()

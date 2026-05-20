"""
tests/test_client.py
--------------------
Unit tests for BinanceFuturesClient (bot/client.py).

The Binance SDK is mocked entirely — no real network calls are made.
Tests verify:
- Correct initialisation and URL overrides
- Time-sync (timestamp_offset) is applied on startup
- Missing credentials raise MissingCredentialsError
- ping() delegates to futures_ping()
- place_order() builds the correct payload for MARKET and LIMIT
- Binance API errors are wrapped into domain exceptions
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch, call

import pytest
from binance.exceptions import BinanceAPIException, BinanceRequestException

from bot.exceptions import (
    BinanceClientError,
    MissingCredentialsError,
    OrderPlacementError,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

ENV_VARS = {
    "BINANCE_API_KEY": "fake_key_abc123",
    "BINANCE_API_SECRET": "fake_secret_xyz789",
}


def _make_client(mock_inner: MagicMock):
    """Patch binance.client.Client and return an initialised BinanceFuturesClient."""
    with patch("bot.client.Client", return_value=mock_inner), patch.dict(
        "os.environ", ENV_VARS
    ):
        from bot.client import BinanceFuturesClient
        return BinanceFuturesClient()


# ═══════════════════════════════════════════════════════════════════════════════
# Initialisation
# ═══════════════════════════════════════════════════════════════════════════════


class TestClientInit:
    def test_raises_when_api_key_missing(self):
        with patch.dict("os.environ", {"BINANCE_API_KEY": "", "BINANCE_API_SECRET": "s"}):
            from bot.client import BinanceFuturesClient
            with pytest.raises(MissingCredentialsError, match="BINANCE_API_KEY"):
                BinanceFuturesClient()

    def test_raises_when_api_secret_missing(self):
        with patch.dict("os.environ", {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": ""}):
            from bot.client import BinanceFuturesClient
            with pytest.raises(MissingCredentialsError, match="BINANCE_API_SECRET"):
                BinanceFuturesClient()

    def test_futures_url_overridden_to_testnet(self, patched_client):
        assert "testnet.binancefuture.com" in patched_client._client.FUTURES_URL

    def test_timestamp_offset_set_on_init(self, patched_client):
        # _sync_time() must have called futures_time() during __init__
        patched_client._client.futures_time.assert_called_once()

    def test_timestamp_offset_applied(self, patched_client):
        # The offset attribute must have been written (even if 0)
        assert hasattr(patched_client._client, "timestamp_offset")


# ═══════════════════════════════════════════════════════════════════════════════
# ping()
# ═══════════════════════════════════════════════════════════════════════════════


class TestClientPing:
    def test_ping_returns_true_on_success(self, patched_client):
        patched_client._client.futures_ping.return_value = {}
        assert patched_client.ping() is True

    def test_ping_calls_futures_ping(self, patched_client):
        patched_client.ping()
        patched_client._client.futures_ping.assert_called()

    def test_ping_raises_binance_client_error_on_failure(self, patched_client):
        patched_client._client.futures_ping.side_effect = Exception("timeout")
        with pytest.raises(BinanceClientError, match="Ping failed"):
            patched_client.ping()


# ═══════════════════════════════════════════════════════════════════════════════
# place_order() — MARKET
# ═══════════════════════════════════════════════════════════════════════════════


class TestPlaceMarketOrder:
    def test_market_order_calls_correct_params(self, patched_client, market_order_response):
        patched_client._client.futures_create_order.return_value = market_order_response
        patched_client.place_order("BTCUSDT", "BUY", "MARKET", 0.001)

        patched_client._client.futures_create_order.assert_called_once_with(
            symbol="BTCUSDT",
            side="BUY",
            type="MARKET",
            quantity=0.001,
        )

    def test_market_order_returns_response_dict(self, patched_client, market_order_response):
        patched_client._client.futures_create_order.return_value = market_order_response
        result = patched_client.place_order("BTCUSDT", "BUY", "MARKET", 0.001)
        assert result["orderId"] == 123456789
        assert result["status"] == "FILLED"

    def test_market_order_no_price_in_payload(self, patched_client, market_order_response):
        patched_client._client.futures_create_order.return_value = market_order_response
        patched_client.place_order("BTCUSDT", "SELL", "MARKET", 0.001)
        call_kwargs = patched_client._client.futures_create_order.call_args.kwargs
        assert "price" not in call_kwargs
        assert "timeInForce" not in call_kwargs


# ═══════════════════════════════════════════════════════════════════════════════
# place_order() — LIMIT
# ═══════════════════════════════════════════════════════════════════════════════


class TestPlaceLimitOrder:
    def test_limit_order_calls_correct_params(self, patched_client, limit_order_response):
        patched_client._client.futures_create_order.return_value = limit_order_response
        patched_client.place_order("BTCUSDT", "SELL", "LIMIT", 0.001, price=95000.0)

        patched_client._client.futures_create_order.assert_called_once_with(
            symbol="BTCUSDT",
            side="SELL",
            type="LIMIT",
            quantity=0.001,
            price=95000.0,
            timeInForce="GTC",
        )

    def test_limit_order_returns_response_dict(self, patched_client, limit_order_response):
        patched_client._client.futures_create_order.return_value = limit_order_response
        result = patched_client.place_order("BTCUSDT", "SELL", "LIMIT", 0.001, price=95000.0)
        assert result["orderId"] == 987654321
        assert result["status"] == "NEW"

    def test_limit_order_without_price_raises(self, patched_client):
        with pytest.raises(OrderPlacementError, match="price must be provided"):
            patched_client.place_order("BTCUSDT", "BUY", "LIMIT", 0.001, price=None)


# ═══════════════════════════════════════════════════════════════════════════════
# Error handling
# ═══════════════════════════════════════════════════════════════════════════════


class TestClientErrorHandling:
    def _make_api_exception(self, code: int, message: str) -> BinanceAPIException:
        """Build a BinanceAPIException with the given code and message."""
        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.json.return_value = {"code": code, "msg": message}
        mock_response.text = f'{{"code":{code},"msg":"{message}"}}'
        exc = BinanceAPIException(mock_response, 400, mock_response.text)
        return exc

    def test_api_exception_wrapped_as_order_placement_error(self, patched_client):
        patched_client._client.futures_create_order.side_effect = (
            self._make_api_exception(-1121, "Invalid symbol.")
        )
        with pytest.raises(OrderPlacementError, match="Binance API error"):
            patched_client.place_order("INVALID", "BUY", "MARKET", 0.001)

    def test_request_exception_wrapped_as_client_error(self, patched_client):
        patched_client._client.futures_create_order.side_effect = BinanceRequestException(
            "Connection refused"
        )
        with pytest.raises(BinanceClientError, match="Network"):
            patched_client.place_order("BTCUSDT", "BUY", "MARKET", 0.001)

    def test_generic_exception_wrapped_as_client_error(self, patched_client):
        patched_client._client.futures_create_order.side_effect = RuntimeError("unexpected")
        with pytest.raises(BinanceClientError, match="Unexpected error"):
            patched_client.place_order("BTCUSDT", "BUY", "MARKET", 0.001)

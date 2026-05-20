"""
tests/test_orders.py
--------------------
Unit tests for bot/orders.py — business logic layer.

The BinanceFuturesClient is replaced with a MagicMock so tests exercise the
routing and logging logic in orders.py without making real API calls.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from bot.exceptions import OrderPlacementError
from bot.orders import place_limit_order, place_market_order, place_order


# ── Fixture: mock BinanceFuturesClient ────────────────────────────────────────


@pytest.fixture()
def mock_client(market_order_response, limit_order_response):
    """MagicMock that mimics BinanceFuturesClient.place_order."""
    client = MagicMock()

    def _route(**kwargs):
        return (
            market_order_response
            if kwargs.get("order_type") == "MARKET"
            else limit_order_response
        )

    client.place_order.side_effect = _route
    return client


# ═══════════════════════════════════════════════════════════════════════════════
# place_market_order()
# ═══════════════════════════════════════════════════════════════════════════════


class TestPlaceMarketOrder:
    def test_delegates_to_client_place_order(self, mock_client, market_order_response):
        mock_client.place_order.return_value = market_order_response
        mock_client.place_order.side_effect = None  # use return_value
        result = place_market_order(mock_client, "BTCUSDT", "BUY", 0.001)
        mock_client.place_order.assert_called_once_with(
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity=0.001,
        )

    def test_returns_raw_response(self, mock_client, market_order_response):
        mock_client.place_order.return_value = market_order_response
        mock_client.place_order.side_effect = None
        result = place_market_order(mock_client, "BTCUSDT", "BUY", 0.001)
        assert result["orderId"] == market_order_response["orderId"]
        assert result["status"] == "FILLED"

    def test_propagates_order_placement_error(self, mock_client):
        mock_client.place_order.side_effect = OrderPlacementError("rejected")
        with pytest.raises(OrderPlacementError):
            place_market_order(mock_client, "BTCUSDT", "BUY", 0.001)


# ═══════════════════════════════════════════════════════════════════════════════
# place_limit_order()
# ═══════════════════════════════════════════════════════════════════════════════


class TestPlaceLimitOrder:
    def test_delegates_to_client_place_order_with_price(self, mock_client, limit_order_response):
        mock_client.place_order.return_value = limit_order_response
        mock_client.place_order.side_effect = None
        place_limit_order(mock_client, "BTCUSDT", "SELL", 0.001, 95000.0)
        mock_client.place_order.assert_called_once_with(
            symbol="BTCUSDT",
            side="SELL",
            order_type="LIMIT",
            quantity=0.001,
            price=95000.0,
            time_in_force="GTC",
        )

    def test_returns_raw_response(self, mock_client, limit_order_response):
        mock_client.place_order.return_value = limit_order_response
        mock_client.place_order.side_effect = None
        result = place_limit_order(mock_client, "BTCUSDT", "SELL", 0.001, 95000.0)
        assert result["orderId"] == limit_order_response["orderId"]

    def test_custom_time_in_force_passed_through(self, mock_client, limit_order_response):
        mock_client.place_order.return_value = limit_order_response
        mock_client.place_order.side_effect = None
        place_limit_order(mock_client, "BTCUSDT", "BUY", 0.001, 90000.0, time_in_force="IOC")
        call_kwargs = mock_client.place_order.call_args.kwargs
        assert call_kwargs["time_in_force"] == "IOC"


# ═══════════════════════════════════════════════════════════════════════════════
# place_order() — router
# ═══════════════════════════════════════════════════════════════════════════════


class TestPlaceOrderRouter:
    def test_routes_market_correctly(self, mock_client, market_order_response):
        mock_client.place_order.return_value = market_order_response
        mock_client.place_order.side_effect = None
        result = place_order(mock_client, "BTCUSDT", "BUY", "MARKET", 0.001)
        assert result["status"] == "FILLED"

    def test_routes_limit_correctly(self, mock_client, limit_order_response):
        mock_client.place_order.return_value = limit_order_response
        mock_client.place_order.side_effect = None
        result = place_order(mock_client, "BTCUSDT", "SELL", "LIMIT", 0.001, price=95000.0)
        assert result["orderId"] == limit_order_response["orderId"]

    def test_limit_without_price_raises(self, mock_client):
        with pytest.raises(OrderPlacementError, match="price is required"):
            place_order(mock_client, "BTCUSDT", "BUY", "LIMIT", 0.001, price=None)

    def test_unsupported_order_type_raises(self, mock_client):
        with pytest.raises(OrderPlacementError, match="Unsupported order type"):
            place_order(mock_client, "BTCUSDT", "BUY", "STOP_MARKET", 0.001)

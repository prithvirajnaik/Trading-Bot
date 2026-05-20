"""
tests/test_validators.py
------------------------
Unit tests for bot/validators.py.

All validators are pure functions with no I/O — no mocking required.
Tests cover happy paths, edge cases, and every documented error condition.
"""

from __future__ import annotations

import pytest

from bot.exceptions import ValidationError
from bot.validators import (
    validate_order_inputs,
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_symbol,
)


# ═══════════════════════════════════════════════════════════════════════════════
# validate_symbol
# ═══════════════════════════════════════════════════════════════════════════════


class TestValidateSymbol:
    def test_valid_symbol_returned_uppercase(self):
        assert validate_symbol("btcusdt") == "BTCUSDT"

    def test_leading_trailing_whitespace_stripped(self):
        assert validate_symbol("  ETHUSDT  ") == "ETHUSDT"

    def test_mixed_case_normalised(self):
        assert validate_symbol("BtCuSdT") == "BTCUSDT"

    def test_empty_string_raises(self):
        with pytest.raises(ValidationError, match="Symbol is required"):
            validate_symbol("")

    def test_whitespace_only_raises(self):
        with pytest.raises(ValidationError, match="Symbol is required"):
            validate_symbol("   ")


# ═══════════════════════════════════════════════════════════════════════════════
# validate_side
# ═══════════════════════════════════════════════════════════════════════════════


class TestValidateSide:
    @pytest.mark.parametrize("side", ["BUY", "SELL"])
    def test_valid_sides_accepted(self, side):
        assert validate_side(side) == side

    @pytest.mark.parametrize("side", ["buy", "sell", "Buy", "Sell"])
    def test_lowercase_side_normalised(self, side):
        assert validate_side(side) in ("BUY", "SELL")

    def test_invalid_side_raises(self):
        with pytest.raises(ValidationError, match="Invalid side"):
            validate_side("HOLD")

    def test_empty_side_raises(self):
        with pytest.raises(ValidationError, match="Side is required"):
            validate_side("")

    def test_numeric_side_raises(self):
        with pytest.raises(ValidationError, match="Invalid side"):
            validate_side("1")


# ═══════════════════════════════════════════════════════════════════════════════
# validate_order_type
# ═══════════════════════════════════════════════════════════════════════════════


class TestValidateOrderType:
    @pytest.mark.parametrize("otype", ["MARKET", "LIMIT"])
    def test_valid_order_types_accepted(self, otype):
        assert validate_order_type(otype) == otype

    def test_lowercase_market_normalised(self):
        assert validate_order_type("market") == "MARKET"

    def test_invalid_type_raises(self):
        with pytest.raises(ValidationError, match="Invalid order type"):
            validate_order_type("STOP")

    def test_empty_type_raises(self):
        with pytest.raises(ValidationError, match="Order type is required"):
            validate_order_type("")


# ═══════════════════════════════════════════════════════════════════════════════
# validate_quantity
# ═══════════════════════════════════════════════════════════════════════════════


class TestValidateQuantity:
    def test_positive_float_accepted(self):
        assert validate_quantity(0.001) == pytest.approx(0.001)

    def test_positive_int_accepted(self):
        assert validate_quantity(1) == pytest.approx(1.0)

    def test_string_float_accepted(self):
        assert validate_quantity("0.5") == pytest.approx(0.5)

    def test_zero_raises(self):
        with pytest.raises(ValidationError, match="greater than 0"):
            validate_quantity(0)

    def test_negative_raises(self):
        with pytest.raises(ValidationError, match="greater than 0"):
            validate_quantity(-1.5)

    def test_non_numeric_string_raises(self):
        with pytest.raises(ValidationError, match="numeric"):
            validate_quantity("abc")

    def test_none_raises(self):
        with pytest.raises(ValidationError, match="numeric"):
            validate_quantity(None)


# ═══════════════════════════════════════════════════════════════════════════════
# validate_price
# ═══════════════════════════════════════════════════════════════════════════════


class TestValidatePrice:
    # ── MARKET orders ─────────────────────────────────────────────────────────

    def test_market_price_none_returns_none(self):
        assert validate_price(None, "MARKET") is None

    def test_market_price_provided_returns_none(self):
        # Price is silently ignored for MARKET orders.
        assert validate_price(50000.0, "MARKET") is None

    # ── LIMIT orders ──────────────────────────────────────────────────────────

    def test_limit_valid_price_accepted(self):
        assert validate_price(95000.0, "LIMIT") == pytest.approx(95000.0)

    def test_limit_string_price_accepted(self):
        assert validate_price("95000", "LIMIT") == pytest.approx(95000.0)

    def test_limit_missing_price_raises(self):
        with pytest.raises(ValidationError, match="Price is required"):
            validate_price(None, "LIMIT")

    def test_limit_zero_price_raises(self):
        with pytest.raises(ValidationError, match="greater than 0"):
            validate_price(0, "LIMIT")

    def test_limit_negative_price_raises(self):
        with pytest.raises(ValidationError, match="greater than 0"):
            validate_price(-100, "LIMIT")

    def test_limit_non_numeric_price_raises(self):
        with pytest.raises(ValidationError, match="numeric"):
            validate_price("moon", "LIMIT")


# ═══════════════════════════════════════════════════════════════════════════════
# validate_order_inputs  (composite)
# ═══════════════════════════════════════════════════════════════════════════════


class TestValidateOrderInputs:
    def test_valid_market_order_returns_dict(self):
        result = validate_order_inputs(
            symbol="btcusdt",
            side="buy",
            order_type="market",
            quantity="0.001",
        )
        assert result == {
            "symbol": "BTCUSDT",
            "side": "BUY",
            "order_type": "MARKET",
            "quantity": pytest.approx(0.001),
            "price": None,
        }

    def test_valid_limit_order_returns_dict(self):
        result = validate_order_inputs(
            symbol="ETHUSDT",
            side="SELL",
            order_type="LIMIT",
            quantity=0.5,
            price=3000.0,
        )
        assert result["price"] == pytest.approx(3000.0)
        assert result["order_type"] == "LIMIT"

    def test_invalid_symbol_propagates(self):
        with pytest.raises(ValidationError):
            validate_order_inputs("", "BUY", "MARKET", 0.001)

    def test_invalid_qty_propagates(self):
        with pytest.raises(ValidationError):
            validate_order_inputs("BTCUSDT", "BUY", "MARKET", -5)

    def test_limit_missing_price_propagates(self):
        with pytest.raises(ValidationError, match="Price is required"):
            validate_order_inputs("BTCUSDT", "BUY", "LIMIT", 0.001)

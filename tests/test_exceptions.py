"""
tests/test_exceptions.py
------------------------
Tests for the custom exception hierarchy in bot/exceptions.py.

Verifies:
- Every custom exception is raise-able and catch-able.
- The TradingBotError base class catches all children.
- Exception messages are preserved.
- Chained exceptions (__cause__) propagate correctly.
"""

from __future__ import annotations

import pytest

from bot.exceptions import (
    BinanceClientError,
    MissingCredentialsError,
    OrderPlacementError,
    TradingBotError,
    ValidationError,
)


class TestExceptionHierarchy:
    """All custom exceptions must be subclasses of TradingBotError."""

    @pytest.mark.parametrize(
        "exc_class",
        [ValidationError, BinanceClientError, OrderPlacementError, MissingCredentialsError],
    )
    def test_is_subclass_of_trading_bot_error(self, exc_class):
        assert issubclass(exc_class, TradingBotError)

    @pytest.mark.parametrize(
        "exc_class",
        [ValidationError, BinanceClientError, OrderPlacementError, MissingCredentialsError],
    )
    def test_is_subclass_of_exception(self, exc_class):
        assert issubclass(exc_class, Exception)


class TestExceptionMessages:
    """Exception messages must be preserved and accessible."""

    def test_validation_error_message(self):
        exc = ValidationError("quantity must be > 0")
        assert str(exc) == "quantity must be > 0"

    def test_binance_client_error_message(self):
        exc = BinanceClientError("connection refused")
        assert str(exc) == "connection refused"

    def test_order_placement_error_message(self):
        exc = OrderPlacementError("LOT_SIZE filter violation")
        assert str(exc) == "LOT_SIZE filter violation"

    def test_missing_credentials_error_message(self):
        exc = MissingCredentialsError("BINANCE_API_KEY is missing")
        assert str(exc) == "BINANCE_API_KEY is missing"


class TestExceptionRaiseAndCatch:
    """Exceptions must be raise-able and caught by their own type."""

    def test_raise_validation_error(self):
        with pytest.raises(ValidationError):
            raise ValidationError("bad input")

    def test_raise_order_placement_error(self):
        with pytest.raises(OrderPlacementError):
            raise OrderPlacementError("rejected by exchange")

    def test_base_class_catches_all_children(self):
        """A single `except TradingBotError` should catch any child."""
        for exc_class in (
            ValidationError,
            BinanceClientError,
            OrderPlacementError,
            MissingCredentialsError,
        ):
            with pytest.raises(TradingBotError):
                raise exc_class("test")

    def test_chained_exception_cause_preserved(self):
        original = ValueError("original error")
        try:
            raise OrderPlacementError("wrapped") from original
        except OrderPlacementError as exc:
            assert exc.__cause__ is original

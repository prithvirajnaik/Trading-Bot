"""
bot/validators.py
-----------------
Input validation layer — all user-supplied arguments are validated here
*before* any API call is made.

Design principles:
- Each validator raises :class:`~bot.exceptions.ValidationError` with a
  clear, user-facing message on failure.
- Validators are pure functions with no side-effects; they are easily unit-
  testable in isolation.
- The top-level ``validate_order_inputs`` function is the single entry point
  for the CLI layer.
"""

from __future__ import annotations

from typing import Optional

from bot.exceptions import ValidationError
from bot.logging_config import get_logger

logger = get_logger("trading_bot.validators")

# ── Allowed values ────────────────────────────────────────────────────────────

VALID_SIDES: frozenset[str] = frozenset({"BUY", "SELL"})
VALID_ORDER_TYPES: frozenset[str] = frozenset({"MARKET", "LIMIT"})


# ── Individual validators ─────────────────────────────────────────────────────


def validate_symbol(symbol: str) -> str:
    """Validate and normalise the trading symbol.

    Args:
        symbol: Raw symbol string supplied by the user.

    Returns:
        Normalised (uppercase, stripped) symbol string.

    Raises:
        ValidationError: If the symbol is empty after stripping.
    """
    if not symbol or not symbol.strip():
        msg = "Symbol is required and cannot be empty."
        logger.warning("Validation failed — %s", msg)
        raise ValidationError(msg)

    normalised = symbol.strip().upper()
    logger.debug("Symbol validated: %s", normalised)
    return normalised


def validate_side(side: str) -> str:
    """Validate the order side (BUY / SELL).

    Args:
        side: Raw side string supplied by the user.

    Returns:
        Normalised (uppercase) side string.

    Raises:
        ValidationError: If *side* is not ``BUY`` or ``SELL``.
    """
    if not side or not side.strip():
        msg = "Side is required. Allowed values: BUY, SELL."
        logger.warning("Validation failed — %s", msg)
        raise ValidationError(msg)

    normalised = side.strip().upper()
    if normalised not in VALID_SIDES:
        msg = f"Invalid side '{side}'. Allowed values: BUY, SELL."
        logger.warning("Validation failed — %s", msg)
        raise ValidationError(msg)

    logger.debug("Side validated: %s", normalised)
    return normalised


def validate_order_type(order_type: str) -> str:
    """Validate the order type (MARKET / LIMIT).

    Args:
        order_type: Raw order type string supplied by the user.

    Returns:
        Normalised (uppercase) order type string.

    Raises:
        ValidationError: If *order_type* is not ``MARKET`` or ``LIMIT``.
    """
    if not order_type or not order_type.strip():
        msg = "Order type is required. Allowed values: MARKET, LIMIT."
        logger.warning("Validation failed — %s", msg)
        raise ValidationError(msg)

    normalised = order_type.strip().upper()
    if normalised not in VALID_ORDER_TYPES:
        msg = f"Invalid order type '{order_type}'. Allowed values: MARKET, LIMIT."
        logger.warning("Validation failed — %s", msg)
        raise ValidationError(msg)

    logger.debug("Order type validated: %s", normalised)
    return normalised


def validate_quantity(quantity: str | float) -> float:
    """Validate the order quantity.

    Accepts either a raw string (from argparse) or a pre-converted float.

    Args:
        quantity: Raw quantity value supplied by the user.

    Returns:
        Positive float quantity.

    Raises:
        ValidationError: If *quantity* is not numeric or is ≤ 0.
    """
    try:
        qty = float(quantity)
    except (TypeError, ValueError):
        msg = f"Invalid quantity '{quantity}'. Quantity must be a numeric value."
        logger.warning("Validation failed — %s", msg)
        raise ValidationError(msg)

    if qty <= 0:
        msg = f"Invalid quantity '{quantity}'. Quantity must be greater than 0."
        logger.warning("Validation failed — %s", msg)
        raise ValidationError(msg)

    logger.debug("Quantity validated: %s", qty)
    return qty


def validate_price(price: Optional[str | float], order_type: str) -> Optional[float]:
    """Validate the order price (required for LIMIT orders, ignored for MARKET).

    Args:
        price: Raw price value supplied by the user, or ``None``.
        order_type: Normalised order type string (``MARKET`` or ``LIMIT``).

    Returns:
        Positive float price for LIMIT orders, ``None`` for MARKET orders.

    Raises:
        ValidationError: If *order_type* is ``LIMIT`` and *price* is absent,
            non-numeric, or ≤ 0.
    """
    if order_type == "MARKET":
        if price is not None:
            logger.debug(
                "Price '%s' supplied for MARKET order — it will be ignored.", price
            )
        return None

    # LIMIT order — price is mandatory.
    if price is None:
        msg = "Price is required for LIMIT orders."
        logger.warning("Validation failed — %s", msg)
        raise ValidationError(msg)

    try:
        prc = float(price)
    except (TypeError, ValueError):
        msg = f"Invalid price '{price}'. Price must be a numeric value."
        logger.warning("Validation failed — %s", msg)
        raise ValidationError(msg)

    if prc <= 0:
        msg = f"Invalid price '{price}'. Price must be greater than 0."
        logger.warning("Validation failed — %s", msg)
        raise ValidationError(msg)

    logger.debug("Price validated: %s", prc)
    return prc


# ── Composite entry-point ─────────────────────────────────────────────────────


def validate_order_inputs(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: Optional[str | float] = None,
) -> dict:
    """Validate all order inputs in one call.

    Args:
        symbol:     Trading pair symbol (e.g. ``BTCUSDT``).
        side:       Order side — ``BUY`` or ``SELL``.
        order_type: Order type — ``MARKET`` or ``LIMIT``.
        quantity:   Order quantity (must be > 0).
        price:      Limit price (required for ``LIMIT``, ignored for ``MARKET``).

    Returns:
        Dictionary of validated and normalised values::

            {
                "symbol":     "BTCUSDT",
                "side":       "BUY",
                "order_type": "MARKET",
                "quantity":   0.001,
                "price":      None,
            }

    Raises:
        ValidationError: On the first validation failure encountered.
    """
    validated_symbol = validate_symbol(symbol)
    validated_side = validate_side(side)
    validated_type = validate_order_type(order_type)
    validated_qty = validate_quantity(quantity)
    validated_price = validate_price(price, validated_type)

    result = {
        "symbol": validated_symbol,
        "side": validated_side,
        "order_type": validated_type,
        "quantity": validated_qty,
        "price": validated_price,
    }
    logger.info(
        "All inputs validated — symbol=%s side=%s type=%s qty=%s price=%s",
        validated_symbol,
        validated_side,
        validated_type,
        validated_qty,
        validated_price,
    )
    return result

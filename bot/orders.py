"""
bot/orders.py
-------------
Business logic for order placement.

This module sits between the CLI entry-point and the low-level API client.
It is responsible for:
- Orchestrating the order-placement workflow.
- Routing to the correct order-type handler.
- Logging order lifecycle events to the appropriate per-type log file.
- Returning structured, typed response dictionaries.

Keeping business logic here (rather than in ``cli.py``) makes it easy to
drive the same functions from tests, scripts, or a future REST layer.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from bot.client import BinanceFuturesClient
from bot.exceptions import OrderPlacementError
from bot.logging_config import (
    LIMIT_LOGGER_NAME,
    MARKET_LOGGER_NAME,
    get_logger,
)

# Module-level general logger.
logger = get_logger("trading_bot.orders")

# Per-type loggers mirror the dedicated log files.
market_logger = get_logger(MARKET_LOGGER_NAME)
limit_logger = get_logger(LIMIT_LOGGER_NAME)


# ── Internal type alias ───────────────────────────────────────────────────────

OrderResponse = Dict[str, Any]


# ── Public order functions ────────────────────────────────────────────────────


def place_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: float,
) -> OrderResponse:
    """Place a MARKET order on the Binance Futures testnet.

    Args:
        client:   Initialised :class:`~bot.client.BinanceFuturesClient`.
        symbol:   Trading pair (e.g. ``BTCUSDT``).
        side:     ``BUY`` or ``SELL``.
        quantity: Order quantity (must be > 0).

    Returns:
        Structured response dictionary (passthrough of the Binance API dict).

    Raises:
        OrderPlacementError:  If the API rejects the order.
        BinanceClientError:   On network / unexpected errors.
    """
    market_logger.info(
        "MARKET %s %s qty=%s | Sending order request…", side, symbol, quantity
    )

    response = client.place_order(
        symbol=symbol,
        side=side,
        order_type="MARKET",
        quantity=quantity,
    )

    market_logger.info(
        "MARKET %s %s qty=%s | orderId=%s status=%s",
        side,
        symbol,
        quantity,
        response.get("orderId"),
        response.get("status"),
    )
    return response


def place_limit_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    time_in_force: str = "GTC",
) -> OrderResponse:
    """Place a LIMIT order on the Binance Futures testnet.

    Args:
        client:         Initialised :class:`~bot.client.BinanceFuturesClient`.
        symbol:         Trading pair (e.g. ``BTCUSDT``).
        side:           ``BUY`` or ``SELL``.
        quantity:       Order quantity (must be > 0).
        price:          Limit price (must be > 0).
        time_in_force:  ``GTC`` (default), ``IOC``, or ``FOK``.

    Returns:
        Structured response dictionary (passthrough of the Binance API dict).

    Raises:
        OrderPlacementError:  If the API rejects the order.
        BinanceClientError:   On network / unexpected errors.
    """
    limit_logger.info(
        "LIMIT %s %s qty=%s price=%s tif=%s | Sending order request…",
        side,
        symbol,
        quantity,
        price,
        time_in_force,
    )

    response = client.place_order(
        symbol=symbol,
        side=side,
        order_type="LIMIT",
        quantity=quantity,
        price=price,
        time_in_force=time_in_force,
    )

    limit_logger.info(
        "LIMIT %s %s qty=%s price=%s | orderId=%s status=%s",
        side,
        symbol,
        quantity,
        price,
        response.get("orderId"),
        response.get("status"),
    )
    return response


# ── Router ────────────────────────────────────────────────────────────────────


def place_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
    time_in_force: str = "GTC",
) -> OrderResponse:
    """Route an order to the correct handler based on *order_type*.

    This is the single entry point the CLI layer calls.  It delegates to
    :func:`place_market_order` or :func:`place_limit_order` as appropriate.

    Args:
        client:         Initialised :class:`~bot.client.BinanceFuturesClient`.
        symbol:         Trading pair (e.g. ``BTCUSDT``).
        side:           ``BUY`` or ``SELL``.
        order_type:     ``MARKET`` or ``LIMIT``.
        quantity:       Order quantity (must be > 0).
        price:          Limit price (required for ``LIMIT``).
        time_in_force:  ``GTC`` (default), ``IOC``, or ``FOK``.

    Returns:
        Structured Binance API response dictionary.

    Raises:
        OrderPlacementError: For unsupported *order_type* values or API errors.
    """
    logger.debug(
        "place_order called — symbol=%s side=%s type=%s qty=%s price=%s",
        symbol,
        side,
        order_type,
        quantity,
        price,
    )

    if order_type == "MARKET":
        return place_market_order(client, symbol, side, quantity)

    if order_type == "LIMIT":
        if price is None:
            raise OrderPlacementError("price is required for LIMIT orders.")
        return place_limit_order(client, symbol, side, quantity, price, time_in_force)

    raise OrderPlacementError(
        f"Unsupported order type '{order_type}'. Expected MARKET or LIMIT."
    )

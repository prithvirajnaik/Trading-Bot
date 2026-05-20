"""
cli.py
------
Main entry point for the Binance Futures Testnet trading bot CLI.

Usage examples
--------------
MARKET order::

    trading-bot --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

LIMIT order::

    trading-bot --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 95000

Optional flags::

    --no-confirm    Skip the confirmation prompt.
    --log-level     Override the log level (DEBUG / INFO / WARNING). Default: INFO.
"""

from __future__ import annotations

import argparse
import logging
import sys

from bot.exceptions import (
    BinanceClientError,
    MissingCredentialsError,
    OrderPlacementError,
    TradingBotError,
    ValidationError,
)
from bot.logging_config import setup_logging
from bot.utils import (
    confirm_order,
    format_order_request_summary,
    format_order_response,
    print_error_message,
    print_info_message,
    print_success_message,
)
from bot.validators import validate_order_inputs

# ── Bootstrap logging before anything else ────────────────────────────────────
# Actual level is overridden below once args are parsed; this default covers
# any logging that happens during import.
setup_logging(level=logging.DEBUG)


# ── Argument parser ───────────────────────────────────────────────────────────


def build_parser() -> argparse.ArgumentParser:
    """Construct and return the CLI argument parser.

    Returns:
        Configured :class:`argparse.ArgumentParser` instance.
    """
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description=(
            "Binance Futures Testnet (USDT-M) order placement CLI.\n"
            "Places MARKET and LIMIT orders via the Binance Futures Testnet API."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  trading-bot --symbol BTCUSDT --side BUY  --type MARKET --quantity 0.001
  trading-bot --symbol BTCUSDT --side SELL --type LIMIT  --quantity 0.001 --price 95000
        """,
    )

    parser.add_argument(
        "--symbol",
        type=str,
        required=True,
        metavar="SYMBOL",
        help="Trading pair symbol, e.g. BTCUSDT",
    )
    parser.add_argument(
        "--side",
        type=str,
        required=True,
        choices=["BUY", "SELL"],
        metavar="SIDE",
        help="Order side: BUY or SELL",
    )
    parser.add_argument(
        "--type",
        dest="order_type",
        type=str,
        required=True,
        choices=["MARKET", "LIMIT"],
        metavar="TYPE",
        help="Order type: MARKET or LIMIT",
    )
    parser.add_argument(
        "--quantity",
        type=float,
        required=True,
        metavar="QUANTITY",
        help="Order quantity (must be > 0)",
    )
    parser.add_argument(
        "--price",
        type=float,
        required=False,
        default=None,
        metavar="PRICE",
        help="Limit price (required for LIMIT orders, ignored for MARKET)",
    )
    parser.add_argument(
        "--no-confirm",
        action="store_true",
        default=False,
        help="Skip the order confirmation prompt",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        metavar="LEVEL",
        help="Logging verbosity level (default: INFO)",
    )

    return parser


# ── Main workflow ─────────────────────────────────────────────────────────────


def run(args: argparse.Namespace) -> int:
    """Execute the order-placement workflow.

    Args:
        args: Parsed CLI arguments.

    Returns:
        Exit code — ``0`` on success, ``1`` on any handled error.
    """
    # Re-configure logging with the user-supplied level.
    log_level = getattr(logging, args.log_level.upper(), logging.INFO)
    setup_logging(level=log_level)

    # ── 1. Validate inputs ────────────────────────────────────────────────────
    try:
        validated = validate_order_inputs(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
        )
    except ValidationError as exc:
        print_error_message(str(exc))
        return 1

    symbol = validated["symbol"]
    side = validated["side"]
    order_type = validated["order_type"]
    quantity = validated["quantity"]
    price = validated["price"]

    # ── 2. Print order summary ────────────────────────────────────────────────
    print(
        format_order_request_summary(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
        )
    )

    # ── 3. Confirmation prompt ────────────────────────────────────────────────
    if not args.no_confirm:
        confirmed = confirm_order(symbol, side, order_type, quantity)
        if not confirmed:
            print_info_message("Order cancelled by user.")
            return 0

    # ── 4. Initialise client ──────────────────────────────────────────────────
    try:
        from bot.client import BinanceFuturesClient  # local import keeps startup fast

        client = BinanceFuturesClient()
        client.ping()
    except MissingCredentialsError as exc:
        print_error_message(str(exc))
        return 1
    except BinanceClientError as exc:
        print_error_message(f"Could not connect to Binance Futures Testnet: {exc}")
        return 1

    # ── 5. Place order ────────────────────────────────────────────────────────
    try:
        from bot.orders import place_order  # local import

        response = place_order(
            client=client,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
        )
    except OrderPlacementError as exc:
        print_error_message(str(exc))
        return 1
    except BinanceClientError as exc:
        print_error_message(f"Network error while placing order: {exc}")
        return 1

    # ── 6. Print response ─────────────────────────────────────────────────────
    print(format_order_response(response))
    print_success_message(
        f"{order_type} {side} order placed successfully. "
        f"Order ID: {response.get('orderId')}"
    )

    return 0


# ── Entry point ───────────────────────────────────────────────────────────────


def main() -> None:
    """Parse arguments and run the CLI workflow."""
    parser = build_parser()
    args = parser.parse_args()

    try:
        exit_code = run(args)
    except KeyboardInterrupt:
        print_error_message("Aborted by user (KeyboardInterrupt).")
        exit_code = 1
    except TradingBotError as exc:
        # Catch-all for any unhandled domain exceptions.
        print_error_message(str(exc))
        exit_code = 1
    except Exception as exc:  # noqa: BLE001
        # Final safety net — never let a raw traceback reach the user.
        print_error_message(
            f"An unexpected error occurred. Check logs/trading.log for details. ({exc})"
        )
        exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()

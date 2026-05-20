"""
bot/utils.py
------------
Shared helper utilities for the trading bot CLI.

Responsibilities:
- Format raw Binance order responses into clean display dictionaries.
- Print user-facing success / error banners to stdout.
- Provide coloured terminal output (via ``colorama`` when available; degrades
  gracefully to plain text if the library is absent).
"""

from __future__ import annotations

from typing import Any, Dict, Optional

# ── Optional colour support ───────────────────────────────────────────────────

try:
    from colorama import Fore, Style, init as colorama_init

    colorama_init(autoreset=True)
    _COLOR_AVAILABLE = True
except ImportError:  # pragma: no cover
    _COLOR_AVAILABLE = False

    class _FallbackFore:  # noqa: D101
        GREEN = RED = YELLOW = CYAN = MAGENTA = WHITE = RESET = ""

    class _FallbackStyle:  # noqa: D101
        BRIGHT = RESET_ALL = ""

    Fore = _FallbackFore()  # type: ignore[assignment]
    Style = _FallbackStyle()  # type: ignore[assignment]


# ── Banner helpers ────────────────────────────────────────────────────────────

_SEPARATOR = "=" * 42


def _banner(title: str, rows: list[tuple[str, Any]], color: str = "") -> str:
    """Build a formatted banner string.

    Args:
        title:  Banner heading text.
        rows:   List of ``(label, value)`` pairs to display.
        color:  Optional colorama foreground colour code.

    Returns:
        Multi-line banner string ready for printing.
    """
    lines: list[str] = [
        f"{color}{_SEPARATOR}{Style.RESET_ALL}",
        f"{color}{Style.BRIGHT}{title:^42}{Style.RESET_ALL}",
        f"{color}{_SEPARATOR}{Style.RESET_ALL}",
    ]
    for label, value in rows:
        if value is not None:
            lines.append(
                f"{Style.BRIGHT}{label:<22}{Style.RESET_ALL}"
                f"{Fore.WHITE}{value}{Style.RESET_ALL}"
            )
    lines.append(f"{color}{_SEPARATOR}{Style.RESET_ALL}")
    return "\n".join(lines)


# ── Order-specific formatters ─────────────────────────────────────────────────


def format_order_request_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
) -> str:
    """Return a formatted order-request summary banner.

    Args:
        symbol:     Trading pair (e.g. ``BTCUSDT``).
        side:       ``BUY`` or ``SELL``.
        order_type: ``MARKET`` or ``LIMIT``.
        quantity:   Order quantity.
        price:      Limit price (``None`` for MARKET orders).

    Returns:
        Formatted multi-line string for printing.
    """
    rows: list[tuple[str, Any]] = [
        ("Symbol:", symbol),
        ("Side:", side),
        ("Type:", order_type),
        ("Quantity:", quantity),
    ]
    if price is not None:
        rows.append(("Price:", f"{price:,.2f}"))

    return _banner("ORDER REQUEST SUMMARY", rows, color=Fore.CYAN)


def format_order_response(raw_response: Dict[str, Any]) -> str:
    """Return a formatted order-response banner.

    Extracts the most relevant fields from the Binance API response dict.

    Args:
        raw_response: Raw dictionary returned by the Binance API.

    Returns:
        Formatted multi-line string for printing.
    """
    order_id = raw_response.get("orderId", "N/A")
    status = raw_response.get("status", "N/A")
    executed_qty = raw_response.get("executedQty", "N/A")

    # ``avgPrice`` is returned for futures orders; fall back gracefully.
    avg_price = raw_response.get("avgPrice") or raw_response.get("price") or "N/A"
    try:
        avg_price_display = f"{float(avg_price):,.4f}" if avg_price != "N/A" else "N/A"
    except (ValueError, TypeError):
        avg_price_display = str(avg_price)

    # Colour the status field based on its value.
    status_color = {
        "FILLED": Fore.GREEN,
        "NEW": Fore.YELLOW,
        "PARTIALLY_FILLED": Fore.YELLOW,
        "CANCELED": Fore.RED,
        "REJECTED": Fore.RED,
        "EXPIRED": Fore.RED,
    }.get(str(status), Fore.WHITE)

    rows: list[tuple[str, Any]] = [
        ("Order ID:", order_id),
        ("Status:", f"{status_color}{status}{Style.RESET_ALL}"),
        ("Executed Quantity:", executed_qty),
        ("Average Price:", avg_price_display),
    ]

    client_order_id = raw_response.get("clientOrderId")
    if client_order_id:
        rows.append(("Client Order ID:", client_order_id))

    return _banner("ORDER RESPONSE", rows, color=Fore.GREEN)


# ── Terminal message printers ─────────────────────────────────────────────────


def print_success_message(message: str) -> None:
    """Print a green success message to stdout.

    Args:
        message: Human-readable success description.
    """
    tag = f"{Fore.GREEN}{Style.BRIGHT}[SUCCESS]{Style.RESET_ALL}"
    print(f"\n{tag} {message}\n")


def print_error_message(message: str) -> None:
    """Print a red error message to stdout.

    Args:
        message: Human-readable error description.
    """
    tag = f"{Fore.RED}{Style.BRIGHT}[ERROR]{Style.RESET_ALL}"
    print(f"\n{tag} {message}\n")


def print_info_message(message: str) -> None:
    """Print a cyan informational message to stdout.

    Args:
        message: Human-readable informational text.
    """
    tag = f"{Fore.CYAN}{Style.BRIGHT}[INFO]{Style.RESET_ALL}"
    print(f"\n{tag} {message}\n")


def confirm_order(symbol: str, side: str, order_type: str, quantity: float) -> bool:
    """Prompt the user to confirm before placing an order.

    Args:
        symbol:     Trading pair.
        side:       ``BUY`` or ``SELL``.
        order_type: ``MARKET`` or ``LIMIT``.
        quantity:   Order quantity.

    Returns:
        ``True`` if the user confirms, ``False`` otherwise.
    """
    prompt = (
        f"\n{Fore.YELLOW}{Style.BRIGHT}⚠  Confirm order:{Style.RESET_ALL} "
        f"{order_type} {side} {quantity} {symbol} "
        f"[y/N]: "
    )
    try:
        answer = input(prompt).strip().lower()
    except (KeyboardInterrupt, EOFError):
        print()
        return False
    return answer in {"y", "yes"}

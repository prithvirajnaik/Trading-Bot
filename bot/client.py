"""
bot/client.py
-------------
Binance Futures (USDT-M) API client wrapper.

Design goals:
- Single point of truth for all Binance API communication.
- Loads credentials exclusively from environment variables (via ``python-dotenv``).
- Exposes only what the rest of the application needs: ping, place_order,
  and optional symbol-info fetch.
- All network calls are logged at DEBUG level; errors at ERROR level.
- Raises domain-specific exceptions so upper layers never deal with
  raw ``BinanceAPIException`` objects.

Testnet base URL: https://testnet.binancefuture.com
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, Optional

from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException
from dotenv import load_dotenv

from bot.exceptions import BinanceClientError, MissingCredentialsError, OrderPlacementError
from bot.logging_config import get_logger

logger = get_logger("trading_bot.client")

# ── Testnet endpoint ──────────────────────────────────────────────────────────

FUTURES_TESTNET_BASE_URL = "https://testnet.binancefuture.com"
FUTURES_TESTNET_STREAM_URL = "wss://stream.binancefuture.com"


class BinanceFuturesClient:
    """Reusable wrapper around the Binance USDT-M Futures Testnet API.

    Usage::

        client = BinanceFuturesClient()
        client.ping()
        response = client.place_order(
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity=0.001,
        )

    The client is intentionally stateless between calls so it can be
    instantiated once at application startup and reused across many requests.
    """

    def __init__(self, env_file: str = ".env") -> None:
        """Initialise the Binance Futures testnet client.

        Loads API credentials from *env_file* (falls back to OS environment).

        Args:
            env_file: Path to the ``.env`` file relative to the project root.

        Raises:
            MissingCredentialsError: If ``BINANCE_API_KEY`` or
                ``BINANCE_API_SECRET`` are not found in the environment.
            BinanceClientError: If the client cannot be instantiated.
        """
        load_dotenv(env_file)

        api_key = os.getenv("BINANCE_API_KEY", "").strip()
        api_secret = os.getenv("BINANCE_API_SECRET", "").strip()

        if not api_key:
            raise MissingCredentialsError(
                "BINANCE_API_KEY is missing. Please set it in your .env file."
            )
        if not api_secret:
            raise MissingCredentialsError(
                "BINANCE_API_SECRET is missing. Please set it in your .env file."
            )

        logger.debug("Initialising Binance Futures testnet client…")
        try:
            self._client = Client(
                api_key=api_key,
                api_secret=api_secret,
                testnet=True,
            )
            # Override URLs to point explicitly at USDT-M Futures testnet.
            # python-binance's testnet=True targets the Spot testnet only.
            self._client.FUTURES_URL = FUTURES_TESTNET_BASE_URL + "/fapi"
            self._client.FUTURES_DATA_URL = FUTURES_TESTNET_BASE_URL + "/futures/data"
            self._client.FUTURES_TESTNET_URL = FUTURES_TESTNET_BASE_URL + "/fapi"

            # Compensate for any clock skew between this machine and Binance
            # servers.  Without this, requests fail with -1021 (timestamp error)
            # when the local clock is even a few hundred milliseconds off.
            self._sync_time()

            logger.info("Binance Futures testnet client initialised successfully.")
        except (MissingCredentialsError, BinanceClientError):
            raise
        except Exception as exc:
            logger.error("Failed to initialise Binance client: %s", exc)
            raise BinanceClientError(
                f"Could not create Binance client: {exc}"
            ) from exc

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _sync_time(self) -> None:
        """Compute and apply the clock offset between local machine and Binance.

        Binance rejects requests whose timestamp deviates from server time by
        more than ~1 000 ms (error -1021).  This method fetches the Futures
        server time once at startup and stores the signed millisecond delta in
        ``self._client.timestamp_offset`` so that every subsequent signed
        request is automatically adjusted.

        If the time-sync call itself fails (e.g. network issue at startup) we
        log a warning and continue — the request will likely fail later with
        a clear -1021 error rather than an obscure startup crash.
        """
        try:
            local_ms = int(time.time() * 1000)
            server_info = self._client.futures_time()  # {"serverTime": <ms>}
            server_ms = server_info["serverTime"]
            offset_ms = server_ms - local_ms
            self._client.timestamp_offset = offset_ms
            logger.info(
                "Clock sync successful — server_time=%d local_time=%d offset=%+d ms",
                server_ms,
                local_ms,
                offset_ms,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Clock sync skipped (could not fetch server time): %s. "
                "Requests may fail with -1021 if local clock is skewed.",
                exc,
            )

    # ── Connectivity ──────────────────────────────────────────────────────────

    def ping(self) -> bool:
        """Ping the Binance Futures testnet server.

        Returns:
            ``True`` if the server is reachable.

        Raises:
            BinanceClientError: If the ping fails.
        """
        logger.debug("Pinging Binance Futures testnet…")
        try:
            self._client.futures_ping()
            logger.info("Binance Futures testnet ping successful.")
            return True
        except (BinanceAPIException, BinanceRequestException, Exception) as exc:
            logger.error("Ping failed: %s", exc)
            raise BinanceClientError(f"Ping failed: {exc}") from exc

    # ── Order placement ───────────────────────────────────────────────────────

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        time_in_force: str = "GTC",
    ) -> Dict[str, Any]:
        """Place a futures order on the Binance testnet.

        Args:
            symbol:        Trading pair (e.g. ``BTCUSDT``).
            side:          ``BUY`` or ``SELL``.
            order_type:    ``MARKET`` or ``LIMIT``.
            quantity:      Order quantity.
            price:         Limit price — required for ``LIMIT``, ignored for
                           ``MARKET``.
            time_in_force: GTC / IOC / FOK (only relevant for ``LIMIT``).

        Returns:
            Raw Binance API response dictionary.

        Raises:
            OrderPlacementError: If the API returns an error.
            BinanceClientError:  On unexpected network / library errors.
        """
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }
        if order_type == "LIMIT":
            if price is None:
                raise OrderPlacementError(
                    "price must be provided for LIMIT orders."
                )
            params["price"] = price
            params["timeInForce"] = time_in_force

        logger.info(
            "Placing order — symbol=%s side=%s type=%s qty=%s price=%s",
            symbol,
            side,
            order_type,
            quantity,
            price,
        )
        logger.debug("Request payload: %s", params)

        try:
            response: Dict[str, Any] = self._client.futures_create_order(**params)
            logger.info(
                "Order placed — orderId=%s status=%s",
                response.get("orderId"),
                response.get("status"),
            )
            logger.debug("Full response: %s", response)
            return response
        except BinanceAPIException as exc:
            # Log full traceback to file; message only to console.
            logger.error(
                "Binance API error [code=%s]: %s", exc.status_code, exc.message,
                exc_info=True,
            )
            raise OrderPlacementError(
                f"Binance API error (code {exc.status_code}): {exc.message}"
            ) from exc
        except BinanceRequestException as exc:
            logger.error("Binance request error: %s", exc, exc_info=True)
            raise BinanceClientError(f"Network / request error: {exc}") from exc
        except Exception as exc:
            logger.error("Unexpected error placing order: %s", exc, exc_info=True)
            raise BinanceClientError(
                f"Unexpected error while placing order: {exc}"
            ) from exc

    # ── Symbol info (optional) ────────────────────────────────────────────────

    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Fetch exchange info for a specific symbol.

        Useful for validating lot-size / tick-size filters before placing an
        order.  Returns ``None`` if the symbol is not found.

        Args:
            symbol: Trading pair (e.g. ``BTCUSDT``).

        Returns:
            Symbol info dictionary or ``None``.

        Raises:
            BinanceClientError: On network failures.
        """
        logger.debug("Fetching symbol info for %s…", symbol)
        try:
            exchange_info = self._client.futures_exchange_info()
            for sym in exchange_info.get("symbols", []):
                if sym.get("symbol") == symbol:
                    logger.debug("Symbol info retrieved for %s.", symbol)
                    return sym
            logger.warning("Symbol '%s' not found in exchange info.", symbol)
            return None
        except (BinanceAPIException, BinanceRequestException, Exception) as exc:
            logger.error(
                "Error fetching symbol info for %s: %s", symbol, exc, exc_info=True
            )
            raise BinanceClientError(
                f"Could not fetch symbol info for '{symbol}': {exc}"
            ) from exc

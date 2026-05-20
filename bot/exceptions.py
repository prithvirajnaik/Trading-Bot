"""
bot/exceptions.py
-----------------
Custom exception hierarchy for the trading bot.

All exceptions inherit from TradingBotError so callers can catch the entire
family with a single except clause when needed.
"""


class TradingBotError(Exception):
    """Base class for all trading bot exceptions."""


class ValidationError(TradingBotError):
    """Raised when user-supplied input fails validation checks."""


class BinanceClientError(TradingBotError):
    """Raised when the Binance Futures client cannot be initialised or pinged."""


class OrderPlacementError(TradingBotError):
    """Raised when an order request to Binance returns an error."""


class MissingCredentialsError(TradingBotError):
    """Raised when API_KEY or API_SECRET are absent from the environment."""

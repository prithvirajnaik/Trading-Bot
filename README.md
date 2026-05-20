# 🤖 Binance Futures Testnet Trading Bot

A **production-quality Python CLI application** for placing MARKET and LIMIT orders
on the **Binance USDT-M Futures Testnet**.  
Designed as a clean, modular microservice-style project — ready for a backend
Python developer hiring assignment.

---

## ✨ Features

| Feature | Detail |
|---|---|
| **MARKET orders** | Instant execution at best available price |
| **LIMIT orders** | Resting orders at a specified price |
| **BUY & SELL** | Full support for both directions |
| **Input validation** | Every argument is validated before any API call |
| **Confirmation prompt** | Safety gate before live order submission |
| **Structured logging** | Per-type log files (`market_order.log`, `limit_order.log`, `trading.log`) |
| **Coloured CLI output** | Green success / red error banners via `colorama` |
| **Clean error handling** | No raw stack traces — user-facing messages only |
| **Testnet-safe** | Hardwired to `https://testnet.binancefuture.com` |

---

## 📁 Project Structure

```
trading_bot/
│
├── bot/
│   ├── __init__.py          # Package marker + docstring
│   ├── client.py            # BinanceFuturesClient wrapper
│   ├── orders.py            # Business logic (place_market_order, place_limit_order)
│   ├── validators.py        # Input validation (symbol, side, type, qty, price)
│   ├── logging_config.py    # Centralised logging setup
│   ├── exceptions.py        # Custom exception hierarchy
│   └── utils.py             # CLI output helpers (banners, colours, prompts)
│
├── logs/
│   ├── trading.log          # All events (auto-created)
│   ├── market_order.log     # MARKET order events only (auto-created)
│   └── limit_order.log      # LIMIT order events only (auto-created)
│
├── .env                     # Your API keys (never commit this!)
├── .env.example             # Template for .env
├── cli.py                   # Main entry point
├── requirements.txt         # Pinned dependencies
├── README.md                # This file
└── .gitignore               # Excludes .env, logs/, venv/, __pycache__/
```

---

## 🚀 Installation

### Option A: Local Installation (Recommended)

1. Clone the project and navigate to it:
   ```bash
   git clone <your-repo-url>
   cd trading_bot
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS / Linux
   source venv/bin/activate
   ```
3. Install the package (this creates the `trading-bot` command):
   ```bash
   pip install -e .
   ```

### Option B: Docker

If you prefer not to install Python, you can run the bot entirely via Docker:

```bash
# Ensure your .env file is set up first
docker compose build
docker compose run bot --help
```

---

## 🔑 API Key Setup

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Sign in with your Binance account (or create a testnet-only account).
3. Navigate to **API Management** and generate a new Futures Testnet key pair.
4. Copy your **API Key** and **Secret Key**.

> ⚠️  Testnet keys work **only** on the testnet — they cannot touch real funds.

---

## ⚙️ Environment Configuration

Copy the example file and fill in your credentials:

```bash
cp .env.example .env
```

Edit `.env`:

```env
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```

> 🔒 `.env` is listed in `.gitignore` — it will never be committed accidentally.


## 🖥️ Running the CLI

If you installed via `pip install -e .`, use the `trading-bot` command.
*(If using Docker, replace `trading-bot` with `docker compose run bot`)*

### MARKET BUY order

```bash
trading-bot --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### MARKET SELL order

```bash
trading-bot --symbol ETHUSDT --side SELL --type MARKET --quantity 0.01
```

### LIMIT SELL order

```bash
trading-bot --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 95000
```

### Skip confirmation prompt (useful in scripts)

```bash
trading-bot --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --no-confirm
```

### Debug-level logging

```bash
trading-bot --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --log-level DEBUG
```

### Full help

```bash
trading-bot --help
```

---

## 📋 Example Outputs

### Order Request Summary

```
==========================================
          ORDER REQUEST SUMMARY
==========================================
Symbol:               BTCUSDT
Side:                 BUY
Type:                 MARKET
Quantity:             0.001
==========================================
```

### Confirmation Prompt

```
⚠  Confirm order: MARKET BUY 0.001 BTCUSDT [y/N]:
```

### Successful Response

```
==========================================
            ORDER RESPONSE
==========================================
Order ID:             4429581234
Status:               FILLED
Executed Quantity:    0.001
Average Price:        104,250.5000
==========================================

[SUCCESS] MARKET BUY order placed successfully. Order ID: 4429581234
```

### Validation Error

```
[ERROR] Invalid quantity '0'. Quantity must be greater than 0.
```

### Missing Credentials Error

```
[ERROR] BINANCE_API_KEY is missing. Please set it in your .env file.
```

---

## 📝 Logging

Three log files are created automatically inside `logs/`:

| File | Contents |
|---|---|
| `trading.log` | All events from every module |
| `market_order.log` | MARKET order requests and responses only |
| `limit_order.log` | LIMIT order requests and responses only |

### Log format

```
2026-05-19 14:22:11 | INFO     | trading_bot.orders  | MARKET BUY BTCUSDT qty=0.001 | Sending order request…
2026-05-19 14:22:12 | INFO     | trading_bot.orders  | MARKET BUY BTCUSDT qty=0.001 | orderId=4429581234 status=FILLED
```

- **File handlers** capture DEBUG and above.
- **Console handler** (on the root logger) shows WARNING and above — keeping
  the terminal output clean; user-facing messages are handled by `utils.py`.

---

## 🧪 CLI Arguments Reference

| Argument | Required | Description |
|---|---|---|
| `--symbol` | ✅ | Trading pair (e.g. `BTCUSDT`) |
| `--side` | ✅ | `BUY` or `SELL` |
| `--type` | ✅ | `MARKET` or `LIMIT` |
| `--quantity` | ✅ | Numeric value > 0 |
| `--price` | LIMIT only | Limit price > 0 |
| `--no-confirm` | ❌ | Skip confirmation prompt |
| `--log-level` | ❌ | `DEBUG` / `INFO` / `WARNING` / `ERROR` (default: `INFO`) |

---

## 🏗️ Architecture Overview

```
cli.py  (entry point)
   │
   ├─▶ validators.py   — validate all inputs; raise ValidationError on failure
   │
   ├─▶ client.py       — BinanceFuturesClient; wraps python-binance; raises domain exceptions
   │
   ├─▶ orders.py       — business logic; routes to place_market_order / place_limit_order
   │
   ├─▶ utils.py        — format banners; print coloured messages; confirmation prompt
   │
   ├─▶ logging_config.py — setup_logging(); per-type log files
   │
   └─▶ exceptions.py   — TradingBotError hierarchy
```

---

## 📦 Dependencies

| Package | Version | Purpose |
|---|---|---|
| `python-binance` | 1.0.19 | Binance REST API client |
| `python-dotenv` | 1.0.1 | Load `.env` file |
| `colorama` | 0.4.6 | Cross-platform coloured terminal output |
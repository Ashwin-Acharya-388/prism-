"""
config/settings.py
Central configuration for TradeMind AI.
Loads from .env file with safe defaults.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ─── Ollama ───────────────────────────────────────────────
OLLAMA_URL   = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "phi3:mini")

# ─── Alpaca ───────────────────────────────────────────────
ALPACA_API_KEY   = os.getenv("ALPACA_API_KEY", "")
ALPACA_SECRET    = os.getenv("ALPACA_SECRET_KEY", "")
ALPACA_BASE_URL  = os.getenv("ALPACA_BASE_URL", "https://paper-api.alpaca.markets")

# ─── NewsAPI ─────────────────────────────────────────────
NEWS_API_KEY = os.getenv("NEWS_API_KEY", "")

# ─── Agent Weights (must sum to 1.0) ─────────────────────
AGENT_WEIGHTS = {
    "fundamental": 0.20,
    "technical":   0.20,
    "sentiment":   0.25,
    "risk":        0.25,
    "execution":   0.10,
}

# ─── Trading Limits ──────────────────────────────────────
CONFIDENCE_THRESHOLD   = float(os.getenv("CONFIDENCE_THRESHOLD", "0.72"))
MAX_TRADES_PER_DAY     = int(os.getenv("MAX_TRADES_PER_DAY", "2"))
MAX_TRADE_AMOUNT       = float(os.getenv("MAX_TRADE_AMOUNT", "10000"))
MAX_PORTFOLIO_PERCENT  = float(os.getenv("MAX_PORTFOLIO_PERCENT", "0.05"))

# ─── Paths ────────────────────────────────────────────────
import pathlib
BASE_DIR  = pathlib.Path(__file__).parent.parent
LOG_DIR   = BASE_DIR / "logs"
MEM_DIR   = BASE_DIR / "memory"
LOG_DIR.mkdir(exist_ok=True)
MEM_DIR.mkdir(exist_ok=True)

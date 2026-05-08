"""
agents/execution_agent.py
Paper trading execution via Alpaca API.
Tracks daily trade count, validates limits, submits orders.
Falls back to simulation mode if Alpaca is not configured.
"""

import json
from datetime import date
from pathlib import Path
from colorama import Fore, Style
from config.settings import (
    ALPACA_API_KEY, ALPACA_BASE_URL, ALPACA_SECRET,
    MAX_TRADES_PER_DAY, MAX_TRADE_AMOUNT
)

# Trade counter stored as JSON file
COUNTER_FILE = Path(__file__).parent.parent / "logs" / "trade_counter.json"


def _load_counter() -> dict:
    """Load daily trade counter. Resets at midnight."""
    if COUNTER_FILE.exists():
        data = json.loads(COUNTER_FILE.read_text())
        if data.get("date") == str(date.today()):
            return data
    return {"date": str(date.today()), "count": 0}


def _save_counter(data: dict):
    COUNTER_FILE.parent.mkdir(exist_ok=True)
    COUNTER_FILE.write_text(json.dumps(data))


def _get_alpaca_client():
    """Return Alpaca client or None if not configured."""
    if not ALPACA_API_KEY or ALPACA_API_KEY == "your_alpaca_key_here":
        return None
    try:
        import alpaca_trade_api as tradeapi
        return tradeapi.REST(ALPACA_API_KEY, ALPACA_SECRET, ALPACA_BASE_URL)
    except ImportError:
        print(f"{Fore.YELLOW}[Execution] alpaca-trade-api not installed. Simulation mode.{Style.RESET_ALL}")
        return None
    except Exception as e:
        print(f"{Fore.YELLOW}[Execution] Alpaca init failed: {e}. Simulation mode.{Style.RESET_ALL}")
        return None


def run(ticker: str, trade_amount: float, decision: str) -> dict:
    """
    Assess execution feasibility and (if decision=EXECUTE) submit the order.
    Returns: {signal, confidence, reasoning, order_id, simulated}
    """
    print(f"{Fore.CYAN}[Execution] Evaluating order: {decision} {ticker} ${trade_amount:,.0f}{Style.RESET_ALL}")

    counter = _load_counter()

    # Check daily trade limit
    if counter["count"] >= MAX_TRADES_PER_DAY:
        msg = f"Daily trade limit ({MAX_TRADES_PER_DAY}) reached. No more trades today."
        print(f"{Fore.YELLOW}[Execution] {msg}{Style.RESET_ALL}")
        return {
            "signal":     "NEUTRAL",
            "confidence": 0.1,
            "reasoning":  msg,
            "order_id":   None,
            "simulated":  True,
            "can_execute": False,
        }

    # Check amount limit
    if trade_amount > MAX_TRADE_AMOUNT:
        msg = f"Trade amount ${trade_amount:,.0f} exceeds max ${MAX_TRADE_AMOUNT:,.0f}"
        return {
            "signal":     "NEUTRAL",
            "confidence": 0.1,
            "reasoning":  msg,
            "order_id":   None,
            "simulated":  True,
            "can_execute": False,
        }

    # If decision is not EXECUTE, just report readiness
    if decision != "EXECUTE":
        return {
            "signal":     "NEUTRAL",
            "confidence": 0.7,
            "reasoning":  f"Execution agent ready. Daily trades used: {counter['count']}/{MAX_TRADES_PER_DAY}",
            "order_id":   None,
            "simulated":  True,
            "can_execute": True,
        }

    # Attempt real Alpaca paper trade
    api = _get_alpaca_client()

    if api:
        try:
            # Get current price to convert dollars → shares
            asset  = api.get_latest_trade(ticker)
            price  = float(asset.price)
            shares = int(trade_amount / price)

            if shares < 1:
                return {
                    "signal": "NEUTRAL", "confidence": 0.4,
                    "reasoning": f"Trade amount ${trade_amount} too small to buy 1 share at ${price:.2f}",
                    "order_id": None, "simulated": False, "can_execute": False,
                }

            order = api.submit_order(
                symbol=ticker,
                qty=shares,
                side="buy",
                type="market",
                time_in_force="day",
            )

            counter["count"] += 1
            _save_counter(counter)

            print(f"{Fore.GREEN}[Execution] ORDER PLACED: {shares} shares of {ticker} @ ~${price:.2f}{Style.RESET_ALL}")
            return {
                "signal":     "BUY",
                "confidence": 0.95,
                "reasoning":  f"Paper order placed: {shares} shares of {ticker} at market price ~${price:.2f}",
                "order_id":   str(order.id),
                "simulated":  False,
                "can_execute": True,
            }

        except Exception as e:
            print(f"{Fore.RED}[Execution] Alpaca order failed: {e}{Style.RESET_ALL}")
            # Fall through to simulation

    # Simulation mode
    counter["count"] += 1
    _save_counter(counter)

    sim_msg = f"[SIMULATED] Would buy ${trade_amount:,.0f} of {ticker} (Alpaca not configured)"
    print(f"{Fore.YELLOW}[Execution] {sim_msg}{Style.RESET_ALL}")

    return {
        "signal":     "BUY",
        "confidence": 0.75,
        "reasoning":  sim_msg,
        "order_id":   f"SIM-{ticker}-{date.today()}",
        "simulated":  True,
        "can_execute": True,
    }

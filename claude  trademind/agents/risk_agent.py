from __future__ import annotations
"""
agents/risk_agent.py
Safety officer agent. Computes:
- Historical volatility (20-day annualized)
- Value at Risk (95% confidence, 1-day)
- Position sizing (max 5% of portfolio)
- Hard veto conditions

Has VETO POWER — can override all other agents.
"""

import numpy as np
import yfinance as yf
import pandas as pd
from colorama import Fore, Style
from agents.ollama_client import ask_json
from config.settings import MAX_PORTFOLIO_PERCENT, MAX_TRADE_AMOUNT


SYSTEM_PROMPT = """You are a financial risk management agent.
You receive risk metrics for a proposed trade and must assess safety.
Respond ONLY with valid JSON in exactly this format:
{
  "signal": "BUY" | "SELL" | "NEUTRAL",
  "confidence": <float 0.0-1.0>,
  "veto": false,
  "veto_reason": null,
  "recommended_size": <float, dollar amount>,
  "reasoning": "<one sentence about the risk assessment>"
}
If you issue a veto, set "veto": true and provide "veto_reason".
No extra text. No markdown. Only the JSON object."""


def _compute_risk_metrics(ticker: str, trade_amount: float) -> dict:
    """Calculate quantitative risk metrics."""
    df = yf.download(ticker, period="1y", interval="1d", progress=False)

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    if df.empty or len(df) < 30:
        return {"error": "Insufficient data for risk calculation"}

    returns = df["Close"].pct_change().dropna()

    # Volatility (annualized)
    daily_vol = returns.std()
    annual_vol = daily_vol * np.sqrt(252)

    # Value at Risk (95% confidence, 1-day, parametric)
    var_95 = float(np.percentile(returns, 5))  # 5th percentile = 95% VaR
    var_dollar = abs(var_95) * trade_amount

    # Max drawdown (last 90 days)
    recent = df["Close"].tail(90)
    rolling_max = recent.cummax()
    drawdown = ((recent - rolling_max) / rolling_max).min()

    # Current momentum (5-day vs 20-day return)
    ret_5d  = (df["Close"].iloc[-1] - df["Close"].iloc[-5])  / df["Close"].iloc[-5]
    ret_20d = (df["Close"].iloc[-1] - df["Close"].iloc[-20]) / df["Close"].iloc[-20]

    return {
        "annual_volatility":  round(float(annual_vol) * 100, 2),   # %
        "daily_volatility":   round(float(daily_vol) * 100, 2),    # %
        "var_95_pct":         round(abs(var_95) * 100, 2),         # %
        "var_95_dollar":      round(var_dollar, 2),                 # $
        "max_drawdown_90d":   round(float(drawdown) * 100, 2),     # %
        "momentum_5d":        round(float(ret_5d) * 100, 2),       # %
        "momentum_20d":       round(float(ret_20d) * 100, 2),      # %
        "current_price":      round(float(df["Close"].iloc[-1]), 2),
    }


def _check_hard_veto(metrics: dict, trade_amount: float) -> tuple[bool, str | None]:
    """Hard veto rules — these cannot be overridden by confidence."""

    # Rule 1: Extreme volatility (>80% annualized = crypto-level)
    if metrics.get("annual_volatility", 0) > 80:
        return True, f"Extreme volatility ({metrics['annual_volatility']}% annual) exceeds safe threshold"

    # Rule 2: VaR too high relative to trade
    if metrics.get("var_95_dollar", 0) > trade_amount * 0.20:
        return True, f"1-day VaR (${metrics['var_95_dollar']:.0f}) exceeds 20% of trade amount"

    # Rule 3: Severe drawdown ongoing
    if metrics.get("max_drawdown_90d", 0) < -40:
        return True, f"Severe recent drawdown ({metrics['max_drawdown_90d']}%) indicates high risk"

    # Rule 4: Trade exceeds absolute limit
    if trade_amount > MAX_TRADE_AMOUNT:
        return True, f"Trade amount ${trade_amount:,.0f} exceeds maximum ${MAX_TRADE_AMOUNT:,.0f}"

    return False, None


def _recommended_size(metrics: dict, portfolio_value: float, trade_amount: float) -> float:
    """
    Kelly-inspired position sizing with hard cap.
    Never exceed MAX_PORTFOLIO_PERCENT of portfolio.
    """
    max_by_portfolio = portfolio_value * MAX_PORTFOLIO_PERCENT
    max_by_vol       = trade_amount * (1 - metrics.get("annual_volatility", 30) / 200)

    recommended = min(trade_amount, max_by_portfolio, max_by_vol, MAX_TRADE_AMOUNT)
    return max(round(recommended, 2), 0)


def run(ticker: str, trade_amount: float, portfolio_value: float = 100_000) -> dict:
    """
    Run risk assessment on a proposed trade.
    Returns: {signal, confidence, veto, veto_reason, recommended_size, reasoning, metrics}
    """
    print(f"{Fore.CYAN}[Risk] Assessing risk for {ticker} (${trade_amount:,.0f})...{Style.RESET_ALL}")

    try:
        metrics = _compute_risk_metrics(ticker, trade_amount)

        if "error" in metrics:
            return {
                "signal": "NEUTRAL", "confidence": 0.3,
                "veto": False, "veto_reason": None,
                "recommended_size": min(trade_amount * 0.5, MAX_TRADE_AMOUNT),
                "reasoning": metrics["error"],
                "metrics": {}
            }

        # Hard veto check
        is_veto, veto_reason = _check_hard_veto(metrics, trade_amount)
        if is_veto:
            print(f"{Fore.RED}[Risk] VETO ISSUED: {veto_reason}{Style.RESET_ALL}")
            return {
                "signal": "NEUTRAL", "confidence": 0.1,
                "veto": True, "veto_reason": veto_reason,
                "recommended_size": 0,
                "reasoning": f"Trade vetoed: {veto_reason}",
                "metrics": metrics
            }

        rec_size = _recommended_size(metrics, portfolio_value, trade_amount)

        user_prompt = f"""
Ticker: {ticker}
Proposed Trade: ${trade_amount:,.0f}
Recommended Size: ${rec_size:,.0f}
Annual Volatility: {metrics['annual_volatility']}%
1-Day VaR (95%): ${metrics['var_95_dollar']:,.0f} ({metrics['var_95_pct']}%)
Max 90-Day Drawdown: {metrics['max_drawdown_90d']}%
5-Day Momentum: {metrics['momentum_5d']}%
20-Day Momentum: {metrics['momentum_20d']}%

Hard veto check: PASSED (no veto)
Recommended position size: ${rec_size:,.0f}

Assess the risk level and return your signal. Do NOT veto (hard checks passed).
"""
        result = ask_json(SYSTEM_PROMPT, user_prompt)

        # Enforce: no AI-generated veto (only hard veto is real)
        result["veto"]             = False
        result["veto_reason"]      = None
        result["recommended_size"] = rec_size
        result["metrics"]          = metrics

        if result.get("signal") not in ("BUY", "SELL", "NEUTRAL"):
            result["signal"] = "NEUTRAL"
        result["confidence"] = float(result.get("confidence", 0.6))

        print(f"{Fore.GREEN}[Risk] {result['signal']} ({result['confidence']:.2f}) — Size: ${rec_size:,.0f} — {result['reasoning']}{Style.RESET_ALL}")
        return result

    except Exception as e:
        print(f"{Fore.RED}[Risk] Error: {e}{Style.RESET_ALL}")
        return {
            "signal": "NEUTRAL", "confidence": 0.3,
            "veto": False, "veto_reason": None,
            "recommended_size": min(trade_amount * 0.5, MAX_TRADE_AMOUNT),
            "reasoning": f"Risk analysis failed: {str(e)}",
            "metrics": {}
        }

"""
agents/fundamental_agent.py
Analyzes company fundamentals: P/E ratio, debt, cash flow, revenue growth.
Uses yfinance for data. Rule-based scoring + Ollama for reasoning.
"""

import yfinance as yf
from colorama import Fore, Style
from agents.ollama_client import ask_json


SYSTEM_PROMPT = """You are a financial fundamental analysis agent.
You receive company financial metrics and must return a trading signal.
Respond ONLY with valid JSON in exactly this format:
{
  "signal": "BUY" | "SELL" | "NEUTRAL",
  "confidence": <float 0.0-1.0>,
  "reasoning": "<one clear sentence explaining the decision>"
}
No extra text. No markdown. Only the JSON object."""


def _score_fundamentals(info: dict) -> tuple[str, float, list[str]]:
    """
    Rule-based scoring of fundamentals.
    Returns (signal, confidence, list_of_reasons).
    """
    buy_signals  = []
    sell_signals = []

    pe = info.get("trailingPE")
    debt_eq = info.get("debtToEquity")
    fcf = info.get("freeCashflow")
    roe = info.get("returnOnEquity")
    rev_growth = info.get("revenueGrowth")
    current_ratio = info.get("currentRatio")

    # P/E ratio
    if pe:
        if pe < 15:
            buy_signals.append(f"Low P/E ({pe:.1f}) suggests undervalued")
        elif pe > 40:
            sell_signals.append(f"High P/E ({pe:.1f}) suggests overvalued")

    # Debt-to-equity
    if debt_eq:
        if debt_eq < 50:
            buy_signals.append(f"Low debt/equity ({debt_eq:.1f})")
        elif debt_eq > 150:
            sell_signals.append(f"High debt/equity ({debt_eq:.1f})")

    # Free cash flow
    if fcf:
        if fcf > 0:
            buy_signals.append(f"Positive free cash flow (${fcf/1e9:.2f}B)")
        else:
            sell_signals.append(f"Negative free cash flow (${fcf/1e9:.2f}B)")

    # Return on equity
    if roe:
        if roe > 0.15:
            buy_signals.append(f"Strong ROE ({roe*100:.1f}%)")
        elif roe < 0:
            sell_signals.append(f"Negative ROE ({roe*100:.1f}%)")

    # Revenue growth
    if rev_growth:
        if rev_growth > 0.10:
            buy_signals.append(f"Strong revenue growth ({rev_growth*100:.1f}%)")
        elif rev_growth < 0:
            sell_signals.append(f"Declining revenue ({rev_growth*100:.1f}%)")

    # Current ratio (liquidity)
    if current_ratio:
        if current_ratio > 1.5:
            buy_signals.append(f"Good liquidity ratio ({current_ratio:.1f})")
        elif current_ratio < 1.0:
            sell_signals.append(f"Liquidity concern, ratio={current_ratio:.1f}")

    total = len(buy_signals) + len(sell_signals)
    if total == 0:
        return "NEUTRAL", 0.4, ["Insufficient fundamental data"]

    buy_ratio = len(buy_signals) / total

    if buy_ratio >= 0.65:
        confidence = min(0.5 + buy_ratio * 0.4, 0.95)
        return "BUY", round(confidence, 2), buy_signals
    elif buy_ratio <= 0.35:
        confidence = min(0.5 + (1 - buy_ratio) * 0.4, 0.95)
        return "SELL", round(confidence, 2), sell_signals
    else:
        return "NEUTRAL", 0.45, buy_signals + sell_signals


def run(ticker: str) -> dict:
    """
    Run fundamental analysis on a ticker.
    Returns: {signal, confidence, reasoning, raw_data}
    """
    print(f"{Fore.CYAN}[Fundamental] Fetching data for {ticker}...{Style.RESET_ALL}")

    try:
        stock = yf.Ticker(ticker)
        info  = stock.info

        if not info or "symbol" not in info:
            return {
                "signal": "NEUTRAL",
                "confidence": 0.3,
                "reasoning": f"Could not fetch data for {ticker}",
                "raw_data": {}
            }

        # Extract key metrics
        metrics = {
            "symbol":        info.get("symbol", ticker),
            "pe_ratio":      info.get("trailingPE"),
            "debt_equity":   info.get("debtToEquity"),
            "free_cashflow": info.get("freeCashflow"),
            "roe":           info.get("returnOnEquity"),
            "revenue_growth":info.get("revenueGrowth"),
            "current_ratio": info.get("currentRatio"),
            "market_cap":    info.get("marketCap"),
            "sector":        info.get("sector", "Unknown"),
        }

        # Rule-based scoring
        signal, confidence, reasons = _score_fundamentals(info)

        # Ask Ollama to generate clean reasoning
        user_prompt = f"""
Ticker: {ticker}
Sector: {metrics['sector']}
P/E Ratio: {metrics['pe_ratio']}
Debt/Equity: {metrics['debt_equity']}
Free Cash Flow: {metrics['free_cashflow']}
Return on Equity: {metrics['roe']}
Revenue Growth: {metrics['revenue_growth']}
Current Ratio: {metrics['current_ratio']}
Rule-based signals: {reasons}
Rule-based decision: {signal} with {confidence} confidence

Based on these fundamentals, provide your analysis signal.
"""
        result = ask_json(SYSTEM_PROMPT, user_prompt)

        # Validate response fields
        if result.get("signal") not in ("BUY", "SELL", "NEUTRAL"):
            result["signal"] = signal
        result["confidence"] = float(result.get("confidence", confidence))
        result["raw_data"]   = metrics

        print(f"{Fore.GREEN}[Fundamental] {result['signal']} ({result['confidence']:.2f}) — {result['reasoning']}{Style.RESET_ALL}")
        return result

    except Exception as e:
        print(f"{Fore.RED}[Fundamental] Error: {e}{Style.RESET_ALL}")
        return {
            "signal": "NEUTRAL",
            "confidence": 0.3,
            "reasoning": f"Fundamental analysis failed: {str(e)}",
            "raw_data": {}
        }

"""
agents/technical_agent.py
Pure math technical analysis using pandas-ta.
Calculates RSI, MACD, Bollinger Bands, EMA crossovers.
Ollama provides natural language reasoning from the signals.
"""

import yfinance as yf
import pandas as pd
try:
    import pandas_ta as ta
    HAS_PANDAS_TA = True
except ImportError:
    HAS_PANDAS_TA = False

from colorama import Fore, Style
from agents.ollama_client import ask_json


SYSTEM_PROMPT = """You are a technical analysis agent for stock trading.
You receive technical indicator values and must return a trading signal.
Respond ONLY with valid JSON in exactly this format:
{
  "signal": "BUY" | "SELL" | "NEUTRAL",
  "confidence": <float 0.0-1.0>,
  "reasoning": "<one clear sentence about the technical picture>"
}
No extra text. No markdown. Only the JSON object."""


def _compute_indicators(df: pd.DataFrame) -> dict:
    """Compute technical indicators from OHLCV dataframe."""
    indicators = {}

    if HAS_PANDAS_TA:
        # RSI (14-period)
        rsi = ta.rsi(df["Close"], length=14)
        indicators["rsi"] = round(float(rsi.iloc[-1]), 2) if rsi is not None and not rsi.empty else None

        # MACD
        macd_df = ta.macd(df["Close"])
        if macd_df is not None and not macd_df.empty:
            indicators["macd"]        = round(float(macd_df.iloc[-1, 0]), 4)
            indicators["macd_signal"] = round(float(macd_df.iloc[-1, 1]), 4)
            indicators["macd_hist"]   = round(float(macd_df.iloc[-1, 2]), 4)

        # Bollinger Bands
        bb = ta.bbands(df["Close"], length=20)
        if bb is not None and not bb.empty:
            indicators["bb_upper"] = round(float(bb.iloc[-1, 0]), 2)
            indicators["bb_mid"]   = round(float(bb.iloc[-1, 1]), 2)
            indicators["bb_lower"] = round(float(bb.iloc[-1, 2]), 2)

        # EMA 9 and 21
        ema9  = ta.ema(df["Close"], length=9)
        ema21 = ta.ema(df["Close"], length=21)
        if ema9 is not None and ema21 is not None:
            indicators["ema9"]  = round(float(ema9.iloc[-1]), 2)
            indicators["ema21"] = round(float(ema21.iloc[-1]), 2)

    else:
        # Fallback: manual RSI
        delta = df["Close"].diff()
        gain  = delta.where(delta > 0, 0).rolling(14).mean()
        loss  = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs    = gain / loss
        rsi   = 100 - (100 / (1 + rs))
        indicators["rsi"] = round(float(rsi.iloc[-1]), 2)

        # Manual SMA
        indicators["sma20"] = round(float(df["Close"].rolling(20).mean().iloc[-1]), 2)
        indicators["sma50"] = round(float(df["Close"].rolling(50).mean().iloc[-1]), 2)

    # Always include price info
    indicators["current_price"] = round(float(df["Close"].iloc[-1]), 2)
    indicators["price_change_5d"] = round(
        (df["Close"].iloc[-1] - df["Close"].iloc[-5]) / df["Close"].iloc[-5] * 100, 2
    )
    indicators["volume_avg"] = int(df["Volume"].rolling(20).mean().iloc[-1])

    return indicators


def _rule_score(ind: dict) -> tuple[str, float]:
    """Quick rule-based scoring before sending to Ollama."""
    buy = sell = 0

    rsi = ind.get("rsi")
    if rsi:
        if rsi < 35:
            buy += 2  # Oversold
        elif rsi > 65:
            sell += 2  # Overbought

    macd = ind.get("macd")
    macd_sig = ind.get("macd_signal")
    if macd is not None and macd_sig is not None:
        if macd > macd_sig:
            buy += 1   # Bullish crossover
        else:
            sell += 1  # Bearish crossover

    ema9 = ind.get("ema9")
    ema21 = ind.get("ema21")
    if ema9 and ema21:
        if ema9 > ema21:
            buy += 1   # Short-term uptrend
        else:
            sell += 1  # Short-term downtrend

    price = ind.get("current_price")
    bb_lower = ind.get("bb_lower")
    bb_upper = ind.get("bb_upper")
    if price and bb_lower and bb_upper:
        if price < bb_lower:
            buy += 1
        elif price > bb_upper:
            sell += 1

    total = buy + sell
    if total == 0:
        return "NEUTRAL", 0.4

    ratio = buy / total
    if ratio >= 0.65:
        return "BUY", round(0.45 + ratio * 0.45, 2)
    elif ratio <= 0.35:
        return "SELL", round(0.45 + (1 - ratio) * 0.45, 2)
    return "NEUTRAL", 0.45


def run(ticker: str) -> dict:
    """
    Run technical analysis on a ticker.
    Returns: {signal, confidence, reasoning, indicators}
    """
    print(f"{Fore.CYAN}[Technical] Computing indicators for {ticker}...{Style.RESET_ALL}")

    try:
        df = yf.download(ticker, period="3mo", interval="1d", progress=False)

        if df.empty or len(df) < 30:
            return {
                "signal": "NEUTRAL",
                "confidence": 0.3,
                "reasoning": "Insufficient price history for technical analysis",
                "indicators": {}
            }

        # Flatten multi-level columns if needed
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        indicators = _compute_indicators(df)
        signal, confidence = _rule_score(indicators)

        user_prompt = f"""
Ticker: {ticker}
Current Price: ${indicators.get('current_price')}
5-Day Change: {indicators.get('price_change_5d')}%
RSI (14): {indicators.get('rsi')} [<35=oversold, >65=overbought]
MACD: {indicators.get('macd')}, Signal: {indicators.get('macd_signal')}, Histogram: {indicators.get('macd_hist')}
EMA 9: {indicators.get('ema9')}, EMA 21: {indicators.get('ema21')}
Bollinger Bands: Upper={indicators.get('bb_upper')}, Mid={indicators.get('bb_mid')}, Lower={indicators.get('bb_lower')}
Rule-based signal: {signal} ({confidence} confidence)

Analyze these technical indicators and return your signal.
"""
        result = ask_json(SYSTEM_PROMPT, user_prompt)

        if result.get("signal") not in ("BUY", "SELL", "NEUTRAL"):
            result["signal"] = signal
        result["confidence"] = float(result.get("confidence", confidence))
        result["indicators"] = indicators

        print(f"{Fore.GREEN}[Technical] {result['signal']} ({result['confidence']:.2f}) — {result['reasoning']}{Style.RESET_ALL}")
        return result

    except Exception as e:
        print(f"{Fore.RED}[Technical] Error: {e}{Style.RESET_ALL}")
        return {
            "signal": "NEUTRAL",
            "confidence": 0.3,
            "reasoning": f"Technical analysis failed: {str(e)}",
            "indicators": {}
        }

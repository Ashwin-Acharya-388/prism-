# Skill: technical_analysis

## Description

Downloads real OHLCV price data via yfinance and computes technical indicators
using pandas-ta. Signals are generated from RSI, MACD, Bollinger Bands, and EMA
crossovers. phi3:mini provides plain-English reasoning from the indicator values.

## Trigger Phrases

- "technical analysis of {ticker}"
- "check RSI for {ticker}"
- "is {ticker} overbought or oversold"
- "MACD signal for {ticker}"
- "price trend for {ticker}"
- "chart analysis {ticker}"

## Parameters

| Name   | Type   | Required | Description                   |
|--------|--------|----------|-------------------------------|
| ticker | string | yes      | Stock ticker symbol e.g. TSLA |
| period | string | no       | Lookback period (default: 3mo)|

## Execution

```bash
python openclaw_bridge.py --ticker {ticker} --amount {amount} --mode technical
```

## Data Sources

- **yfinance** (free): 3 months of daily OHLCV data, fetched live
- **pandas-ta**: RSI(14), MACD(12,26,9), BBands(20,2), EMA(9), EMA(21)
- Minimum 30 trading days required — returns NEUTRAL if insufficient history

## Indicators & Signals

| Indicator         | BUY signal              | SELL signal             | Weight |
|-------------------|-------------------------|-------------------------|--------|
| RSI(14)           | < 35 (oversold)         | > 65 (overbought)       | ×2     |
| MACD histogram    | MACD > Signal line      | MACD < Signal line      | ×1     |
| EMA crossover     | EMA9 > EMA21            | EMA9 < EMA21            | ×1     |
| Bollinger Bands   | Price < lower band      | Price > upper band      | ×1     |

buy_ratio = buy_signals / total_signals
Confidence = 0.45 + (buy_ratio × 0.45), capped at 0.92

## Output Format

```json
{
  "signal": "BUY | SELL | NEUTRAL",
  "confidence": 0.0,
  "reasoning": "one sentence about the technical picture",
  "indicators": {
    "rsi": null,
    "macd": null,
    "macd_signal": null,
    "macd_hist": null,
    "ema9": null,
    "ema21": null,
    "bb_upper": null,
    "bb_mid": null,
    "bb_lower": null,
    "current_price": null,
    "price_change_5d": null
  }
}
```

## Fallback

If pandas-ta is not installed, falls back to manual RSI calculation using
pandas rolling windows. Signal accuracy slightly lower but functional.

## Memory Integration

Indicators are logged per-ticker per-quarter for trend comparison over time.
Past technical signals readable from `memory/{ticker}/manifest.md`.

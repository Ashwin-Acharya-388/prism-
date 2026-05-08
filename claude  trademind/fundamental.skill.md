# Skill: fundamental_analysis

## Description

Fetches real-time company fundamentals from Yahoo Finance via yfinance and scores
them using rule-based logic + phi3:mini reasoning. Returns a structured trading signal.

## Trigger Phrases

- "analyze fundamentals of {ticker}"
- "what are the financials for {ticker}"
- "check PE ratio for {ticker}"
- "fundamental check {ticker}"
- "is {ticker} fundamentally strong"

## Parameters

| Name   | Type   | Required | Description                        |
|--------|--------|----------|------------------------------------|
| ticker | string | yes      | Stock ticker symbol e.g. AAPL      |
| amount | float  | no       | Trade amount in USD (default 1000) |

## Execution

```bash
python openclaw_bridge.py --ticker {ticker} --amount {amount} --mode fundamental
```

## Data Sources

- **yfinance** (free, no API key): trailingPE, debtToEquity, freeCashflow,
  returnOnEquity, revenueGrowth, currentRatio, marketCap, sector
- All values fetched live at skill invocation time — never cached or hardcoded

## Scoring Logic

| Metric         | BUY condition     | SELL condition     |
|----------------|-------------------|--------------------|
| P/E Ratio      | < 15              | > 40               |
| Debt/Equity    | < 50              | > 150              |
| Free Cash Flow | Positive          | Negative           |
| ROE            | > 15%             | Negative           |
| Revenue Growth | > 10%             | Negative           |
| Current Ratio  | > 1.5             | < 1.0              |

Confidence = 0.5 + (buy_ratio × 0.4), capped at 0.95

## Output Format

```json
{
  "signal": "BUY | SELL | NEUTRAL",
  "confidence": 0.0,
  "reasoning": "one sentence explanation",
  "raw_data": {
    "pe_ratio": null,
    "debt_equity": null,
    "free_cashflow": null,
    "roe": null,
    "revenue_growth": null,
    "current_ratio": null,
    "market_cap": null,
    "sector": ""
  }
}
```

## Error Handling

- If yfinance returns empty data → signal=NEUTRAL, confidence=0.3
- If phi3:mini is unreachable → returns rule-based signal without LLM reasoning
- If ticker is invalid → signal=NEUTRAL, confidence=0.2, reasoning explains error

## Memory Integration

Results are saved to `memory/{ticker}/{year}/Q{n}/` by the bridge automatically.
Read `memory/{ticker}/manifest.md` for past fundamental analysis of this ticker.

# Skill: risk_assessment

## Description

Computes quantitative risk metrics from 1 year of real price history and enforces
hard safety rules. This agent has ABSOLUTE VETO POWER — if it issues a veto, no
trade executes regardless of what the other four agents say.

## Trigger Phrases

- "risk check {ticker}"
- "how risky is {ticker}"
- "VaR for {ticker}"
- "volatility of {ticker}"
- "is it safe to trade {ticker}"
- "position size for {ticker}"

## Parameters

| Name            | Type  | Required | Description                             |
|-----------------|-------|----------|-----------------------------------------|
| ticker          | string| yes      | Stock ticker symbol                     |
| amount          | float | yes      | Proposed trade amount in USD            |
| portfolio_value | float | no       | Total portfolio size (default: $100,000)|

## Execution

```bash
python openclaw_bridge.py --ticker {ticker} --amount {amount} \
  --portfolio {portfolio_value} --mode risk
```

## Data Sources

- **yfinance**: 1 year of daily closing prices (252 trading days)
- All metrics computed from live data — never hardcoded

## Risk Metrics Computed

| Metric                  | Formula                                          |
|-------------------------|--------------------------------------------------|
| Annual Volatility       | daily_std × √252 × 100 (%)                      |
| Daily VaR (95%)         | 5th percentile of daily returns × trade_amount  |
| Max Drawdown (90d)      | min((price - rolling_max) / rolling_max) × 100  |
| 5-day Momentum          | (close[-1] - close[-5]) / close[-5] × 100       |
| 20-day Momentum         | (close[-1] - close[-20]) / close[-20] × 100     |
| Recommended Size        | min(trade, portfolio×5%, trade×(1-vol/200), $10k)|

## Hard Veto Rules (Cannot Be Overridden)

| Rule | Condition | Veto Reason |
|------|-----------|-------------|
| 1 | Annual volatility > 80% | Crypto-level volatility — too dangerous |
| 2 | 1-day VaR > 20% of trade amount | Single-day loss risk too high |
| 3 | 90-day max drawdown < -40% | Stock in severe decline |
| 4 | Trade amount > $10,000 | Exceeds absolute position limit |

If ANY rule triggers → veto=true, recommended_size=0, decision forced to HOLD.

## Output Format

```json
{
  "signal": "BUY | SELL | NEUTRAL",
  "confidence": 0.0,
  "veto": false,
  "veto_reason": null,
  "recommended_size": 0.0,
  "reasoning": "one sentence risk assessment",
  "metrics": {
    "annual_volatility": 0.0,
    "daily_volatility": 0.0,
    "var_95_pct": 0.0,
    "var_95_dollar": 0.0,
    "max_drawdown_90d": 0.0,
    "momentum_5d": 0.0,
    "momentum_20d": 0.0,
    "current_price": 0.0
  }
}
```

## Memory Integration

Risk metrics stored per decision. Useful for tracking how volatility changes
over time for a given ticker. Adaptive weights in `memory/adaptive_weights.yaml`
reflect historical risk agent accuracy — updated after trade outcomes are known.

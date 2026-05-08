# Skill: trade_execution

## Description

Submits paper trades to Alpaca's paper trading API. Tracks daily trade count in
`memory/trade_counter.yaml`. Falls back to simulation mode if Alpaca API keys
are not configured. No real money ever moves — this is simulation only.

## Trigger Phrases

- "execute trade {ticker} ${amount}"
- "place paper order {ticker}"
- "buy {ticker} with ${amount}"
- "submit order {ticker}"

## Parameters

| Name     | Type   | Required | Description                          |
|----------|--------|----------|--------------------------------------|
| ticker   | string | yes      | Stock ticker symbol                  |
| amount   | float  | yes      | Dollar amount to invest              |
| decision | string | yes      | Must be "EXECUTE" to place any order |

## Execution

```bash
python openclaw_bridge.py --ticker {ticker} --amount {amount} \
  --mode execution --decision EXECUTE
```

## API Integration

- **Provider**: Alpaca Markets paper trading (free account at alpaca.markets)
- **Base URL**: `https://paper-api.alpaca.markets`
- **Auth**: ALPACA_API_KEY + ALPACA_SECRET_KEY from `.env`
- **Order type**: Market order, day time-in-force
- **Share calculation**: `shares = floor(amount / current_price)`

## Safety Limits

| Limit                | Value      | Storage                        |
|----------------------|------------|--------------------------------|
| Max trades per day   | 2          | `memory/trade_counter.yaml`    |
| Max single trade     | $10,000    | Hardcoded safety ceiling       |
| Max portfolio alloc  | 5%         | Enforced by risk agent         |
| Real money exposure  | $0 always  | Paper trading endpoint only    |

## Daily Counter

```yaml
# memory/trade_counter.yaml
date: "2026-05-03"
count: 1
trades:
  - ticker: AAPL
    amount: 4500.00
    timestamp: "2026-05-03T09:42:11"
    order_id: "SIM-AAPL-2026-05-03"
    simulated: true
```

Counter resets to 0 automatically via HEARTBEAT.md daily task.

## Output Format

```json
{
  "signal": "BUY | NEUTRAL",
  "confidence": 0.0,
  "reasoning": "explanation of what happened",
  "order_id": "alpaca-order-id or SIM-{ticker}-{date}",
  "simulated": true,
  "can_execute": true,
  "shares_purchased": 0,
  "price_at_execution": 0.0
}
```

## Simulation Mode

If ALPACA_API_KEY is missing or set to placeholder:
- No real API call is made
- order_id = `SIM-{ticker}-{date}`
- simulated = true
- All limits still enforced (daily counter, max amount)
- Behavior is identical to live mode except no HTTP request to Alpaca

## Memory Integration

Each executed (or simulated) trade is logged to `memory/trade_counter.yaml`
and `memory/audit.jsonl` with full details including order_id and simulation status.

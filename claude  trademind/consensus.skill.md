# Skill: consensus_engine

## Description

Aggregates the five agent signals using weighted voting. Computes a buy score and
sell score. Only recommends EXECUTE if buy_score ≥ 0.72 AND risk agent has not
vetoed. Adaptive weights evolve over time based on historical agent accuracy and
are stored in human-readable YAML — fully inspectable without code.

## Trigger Phrases

- "run full consensus on {ticker}"
- "what does TradeMind think about {ticker}"
- "should I buy {ticker} with ${amount}"
- "full analysis {ticker}"
- "trade decision {ticker}"

## Parameters

| Name            | Type  | Required | Description                    |
|-----------------|-------|----------|--------------------------------|
| ticker          | string| yes      | Stock ticker symbol            |
| amount          | float | yes      | Proposed trade in USD          |
| portfolio_value | float | no       | Portfolio size (default $100k) |

## Execution

```bash
python openclaw_bridge.py --ticker {ticker} --amount {amount} --mode full
```

## Agent Weights

Stored in and read from `memory/adaptive_weights.yaml` — not hardcoded.
Default values on first run:

```yaml
fundamental: 0.20
technical:   0.20
sentiment:   0.25
risk:        0.25
execution:   0.10
```

Weights are normalized to sum to 1.0 before each computation.

## Voting Algorithm

```
buy_score  = Σ (weight_i × confidence_i)  for all agents where signal == BUY
sell_score = Σ (weight_i × confidence_i)  for all agents where signal == SELL
NEUTRAL agents contribute 0 to either score

if risk.veto == true          → HOLD  (unconditional)
if execution.can_execute==false → HOLD (daily limit reached)
if buy_score  >= 0.72 AND buy_score  > sell_score → EXECUTE
if sell_score >= 0.72 AND sell_score > buy_score  → HOLD (no short selling)
else                          → HOLD
```

## Adaptive Weight Update

After a trade outcome is known, call:
```bash
python openclaw_bridge.py --update-weights --agent {name} --correct {true|false}
```

Learning rate: 0.02 per outcome. Max weight: 0.50. Min weight: 0.05.
Updated weights saved back to `memory/adaptive_weights.yaml` immediately.

## Output Format

```json
{
  "decision": "EXECUTE | HOLD",
  "buy_score": 0.0,
  "sell_score": 0.0,
  "threshold": 0.72,
  "veto_active": false,
  "veto_reason": null,
  "weights_used": {
    "fundamental": 0.20,
    "technical": 0.20,
    "sentiment": 0.25,
    "risk": 0.25,
    "execution": 0.10
  },
  "individual_votes": {
    "fundamental": {"signal": "", "confidence": 0.0, "reasoning": ""},
    "technical":   {"signal": "", "confidence": 0.0, "reasoning": ""},
    "sentiment":   {"signal": "", "confidence": 0.0, "reasoning": ""},
    "risk":        {"signal": "", "confidence": 0.0, "reasoning": ""},
    "execution":   {"signal": "", "confidence": 0.0, "reasoning": ""}
  }
}
```

## Memory Integration

Every consensus result is written to:
- `memory/audit.jsonl` — full JSONL audit trail
- `memory/{ticker}/{year}/Q{n}/decision_{timestamp}.json` — hierarchical storage
- `memory/{ticker}/{year}/Q{n}/manifest.md` — auto-updated summary table

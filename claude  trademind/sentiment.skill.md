# Skill: sentiment_analysis

## Description

Fetches real financial news headlines and runs them through ProsusAI/finbert —
a BERT model fine-tuned specifically on financial text — to classify sentiment
as positive, negative, or neutral. Aggregates across up to 8 headlines to produce
a single weighted trading signal.

## Trigger Phrases

- "news sentiment for {ticker}"
- "what is the market saying about {ticker}"
- "is the news positive for {ticker}"
- "sentiment check {ticker}"
- "headlines for {ticker}"

## Parameters

| Name         | Type   | Required | Description                        |
|--------------|--------|----------|------------------------------------|
| ticker       | string | yes      | Stock ticker symbol e.g. NVDA      |
| company_name | string | no       | Full name for better news matching |

## Execution

```bash
python openclaw_bridge.py --ticker {ticker} --amount {amount} --mode sentiment
```

## Data Sources (in priority order)

1. **Yahoo Finance news** via `yfinance.Ticker(ticker).news` — free, no API key needed
2. **NewsAPI** — optional enhancement, set NEWS_API_KEY in .env for 100 free calls/day
   - Endpoint: `https://newsapi.org/v2/everything?q={ticker}+stock`

## AI Model

- **Model**: ProsusAI/finbert (HuggingFace Hub)
- **Type**: BERT-based sequence classifier, fine-tuned on ~10,000 financial sentences
- **Labels**: positive, negative, neutral
- **Download**: ~440MB, cached locally after first run
- **Accuracy**: ~70% on financial headlines (vs ~55% for general-purpose BERT)
- **Fallback**: If transformers not installed → Ollama phi3:mini zero-shot sentiment

## Scoring Logic

For each headline:
- positive label → score = +confidence_score
- negative label → score = -confidence_score
- neutral label  → score = 0

avg_score = mean of all headline scores
- avg > +0.15  → BUY,  confidence = min(0.5 + avg×0.6, 0.92)
- avg < -0.15  → SELL, confidence = min(0.5 + |avg|×0.6, 0.92)
- otherwise    → NEUTRAL, confidence = 0.45

## Output Format

```json
{
  "signal": "BUY | SELL | NEUTRAL",
  "confidence": 0.0,
  "reasoning": "one sentence summarizing news sentiment",
  "headlines_analyzed": 0,
  "avg_sentiment_score": 0.0
}
```

## Important Notes

- FinBERT is loaded lazily (only on first sentiment call) to avoid startup delay
- Headlines are truncated to 512 tokens max (FinBERT context limit)
- If fewer than 2 headlines found → NEUTRAL with confidence=0.35
- Sentiment alone never triggers a trade — must combine with 4 other agents

## Memory Integration

Sentiment scores logged per ticker per quarter. Useful for tracking news trend
over time. Read `memory/{ticker}/manifest.md` for historical sentiment context.

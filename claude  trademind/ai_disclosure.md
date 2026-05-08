# AI Disclosure — TradeMind AI
### Samsung PRISM | OpenClaw Hackathon | Clash of the Claws
**Team**: RVCE_TradeMind  
**Theme**: Theme 3 — Productivity Platforms  
**Submission Date**: 8th May 2026

---

## 1. AI Models Used in the Solution

### Model 1: phi3:mini (Microsoft / Ollama)
| Field | Details |
|-------|---------|
| Model | phi3:mini |
| Provider | Microsoft Research, served via Ollama |
| Hosting | Local (on-device, no cloud API) |
| Role | Orchestration LLM — drives OpenClaw Pi Engine reasoning loop |
| Usage | Generates natural-language reasoning strings for each agent's signal. Enforces SOUL.md behavioral boundaries. Reads HEARTBEAT.md for autonomous task scheduling. |
| Input | Technical indicators, fundamental metrics, sentiment scores, risk metrics — all as structured JSON |
| Output | Structured JSON with signal (BUY/SELL/NEUTRAL), confidence (0–1), and one-sentence reasoning |
| Why chosen | Free, local, no API cost, OpenClaw-native Ollama support, sufficient for structured JSON tasks |
| Prompts used | See Section 3 below |

---

### Model 2: ProsusAI/finbert (HuggingFace)
| Field | Details |
|-------|---------|
| Model | ProsusAI/finbert |
| Provider | Prosus AI via HuggingFace Hub |
| Hosting | Local after first download (~440MB) |
| Role | Financial news sentiment classification |
| Usage | Classifies each news headline as positive, negative, or neutral. Aggregates scores across up to 8 headlines to produce a single sentiment signal with confidence. |
| Input | Raw news headline text (up to 512 tokens) |
| Output | Label (positive/negative/neutral) + confidence score per headline |
| Why chosen | Fine-tuned specifically on financial text — 70% accuracy vs 55% for general BERT. More reliable than zero-shot LLM classification for financial sentiment. |
| Fine-tuning | Base model used as-is (no additional fine-tuning in this project). Pre-trained on ~10,000 financial sentences from financial news and analyst reports. |

---

## 2. Data Sources (Not AI Models)

### yfinance (Yahoo Finance Python wrapper)
- **Role**: Real-time stock data — OHLCV prices, company fundamentals
- **Data fetched**: P/E ratio, debt-to-equity, free cash flow, ROE, revenue growth, RSI inputs, MACD inputs, Bollinger Band inputs
- **API key required**: No (free)
- **Used in**: fundamental_agent.py, technical_agent.py, risk_agent.py, sentiment_agent.py (news)

### Alpaca Markets Paper Trading API
- **Role**: Paper trade execution (simulated money, no real funds)
- **API key required**: Yes (free at alpaca.markets)
- **Used in**: execution_agent.py
- **Fallback**: Simulation mode if keys not configured

### NewsAPI (optional)
- **Role**: Additional news headlines for sentiment analysis
- **API key required**: Yes (100 free calls/day at newsapi.org)
- **Fallback**: Yahoo Finance news via yfinance (free, no key needed)

---

## 3. Prompts Used

### Prompt 1: Agent System Prompt (used for all 5 agents)
```
You are a financial [fundamental/technical/sentiment/risk/execution] analysis agent.
You receive [metric type] data and must return a trading signal.
Respond ONLY with valid JSON in exactly this format:
{
  "signal": "BUY" | "SELL" | "NEUTRAL",
  "confidence": <float 0.0-1.0>,
  "reasoning": "<one clear sentence explaining the decision>"
}
No extra text. No markdown. Only the JSON object.
```

### Prompt 2: Fundamental Agent User Prompt
```
Ticker: {ticker}
Sector: {sector}
P/E Ratio: {pe_ratio}
Debt/Equity: {debt_equity}
Free Cash Flow: {free_cashflow}
Return on Equity: {roe}
Revenue Growth: {revenue_growth}
Current Ratio: {current_ratio}
Rule-based signals: {reasons}
Rule-based decision: {signal} with {confidence} confidence

Based on these fundamentals, provide your analysis signal.
```

### Prompt 3: Technical Agent User Prompt
```
Ticker: {ticker}
Current Price: ${current_price}
5-Day Change: {price_change_5d}%
RSI (14): {rsi} [<35=oversold, >65=overbought]
MACD: {macd}, Signal: {macd_signal}, Histogram: {macd_hist}
EMA 9: {ema9}, EMA 21: {ema21}
Bollinger Bands: Upper={bb_upper}, Mid={bb_mid}, Lower={bb_lower}
Rule-based signal: {signal} ({confidence} confidence)

Analyze these technical indicators and return your signal.
```

### Prompt 4: Sentiment Agent User Prompt
```
Ticker: {ticker}
Recent news headlines:
- {headline_1}
- {headline_2}
...
FinBERT sentiment signal: {finbert_signal} (confidence: {finbert_conf})

Based on this news, what is the market sentiment signal?
```

### Prompt 5: Risk Agent User Prompt
```
Ticker: {ticker}
Proposed Trade: ${trade_amount}
Recommended Size: ${rec_size}
Annual Volatility: {annual_vol}%
1-Day VaR (95%): ${var_dollar} ({var_pct}%)
Max 90-Day Drawdown: {max_drawdown}%
5-Day Momentum: {momentum_5d}%
20-Day Momentum: {momentum_20d}%
Hard veto check: PASSED

Assess the risk level and return your signal.
```

---

## 4. AI Tools Used for Project Artifacts

| Artifact | AI Tool Used | How Used |
|----------|-------------|----------|
| SOUL.md | Written manually | No AI used |
| HEARTBEAT.md | Written manually | No AI used |
| Skill.md files | Claude (Anthropic) | Draft generation, refined by team |
| Source code | Claude (Anthropic) | Code generation, reviewed and tested by team |
| README.md | Claude (Anthropic) | Draft generation, refined by team |
| This disclosure | Written manually | No AI used for content |

---

## 5. OpenClaw Integration

TradeMind uses OpenClaw as the agent orchestration framework:

- **SOUL.md**: Defines TradeMind's personality, behavioral constraints, and response format rules enforced by the OpenClaw Pi Engine at every interaction
- **HEARTBEAT.md**: Defines proactive background tasks — morning market scan, weekly weight review, daily counter reset — executed autonomously by OpenClaw daemon
- **Skill.md files**: Define 5 callable skills (fundamental, technical, sentiment, risk, consensus, execution). Each skill invokes `openclaw_bridge.py` as a Python subprocess
- **openclaw_bridge.py**: The integration layer between OpenClaw's TypeScript Skill Execution Layer and TradeMind's Python agent stack
- **memory/**: All memory in plain Markdown and YAML — fully inspectable by OpenClaw without code execution
- **Ollama**: phi3:mini runs locally, integrated with OpenClaw's native Ollama support

---

## 6. No Proprietary Data

All financial data used in this project is fetched from free public sources (Yahoo Finance via yfinance). No proprietary datasets, no paid data subscriptions, no scraped data. All models are open-source or freely available on HuggingFace Hub.

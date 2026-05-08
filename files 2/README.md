# TradeMind AI 🧠📈

**Multi-Agent Financial Decision System**  
Five specialized AI agents. Weighted consensus. Paper trading only. Powered by `phi3:mini` via Ollama.

---

## Architecture

```
                        ┌─────────────────────────────────┐
  User Input            │         orchestrator.py          │
  "Buy AAPL $5000"  ──► │  Coordinates all 5 agents        │
                        └───────────────┬─────────────────┘
                                        │ parallel execution
               ┌────────────────────────┼────────────────────────┐
               │                        │                        │
               ▼                        ▼                        ▼
    ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
    │ Fundamental Agent│    │ Technical Agent  │    │ Sentiment Agent  │
    │ P/E, Debt, FCF   │    │ RSI, MACD, EMA   │    │ FinBERT + News   │
    │ yfinance + Ollama│    │ pandas-ta+Ollama │    │ NewsAPI + Ollama  │
    └────────┬─────────┘    └────────┬─────────┘    └────────┬─────────┘
             │                       │                        │
             └───────────────────────┼────────────────────────┘
                                     │
               ┌─────────────────────┼──────────────────────┐
               ▼                                            ▼
    ┌──────────────────┐                        ┌──────────────────┐
    │   Risk Agent     │                        │ Execution Agent  │
    │ VaR, Volatility  │◄── VETO POWER          │ Alpaca Paper API │
    │ Position Sizing  │                        │ Daily Limits     │
    └────────┬─────────┘                        └────────┬─────────┘
             │                                           │
             └───────────────┬───────────────────────────┘
                             ▼
                  ┌─────────────────────┐
                  │  consensus/engine   │
                  │  Weighted Voting    │
                  │  Threshold: 0.72    │
                  └──────────┬──────────┘
                             │
                    EXECUTE or HOLD
                             │
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
          audit.jsonl    memory/         Alpaca
          (full log)  (hierarchical)   (paper trade)
```

---

## Project Structure

```
trademind/
├── main.py                  # CLI entry point
├── orchestrator.py          # Main coordination logic
├── requirements.txt
├── setup.py                 # One-command setup
├── .env                     # Your API keys (gitignored)
├── .env.example             # Template
│
├── agents/
│   ├── ollama_client.py     # Ollama/phi3:mini interface
│   ├── fundamental_agent.py # P/E, debt, cash flow
│   ├── technical_agent.py   # RSI, MACD, Bollinger
│   ├── sentiment_agent.py   # FinBERT + NewsAPI
│   ├── risk_agent.py        # VaR, volatility, veto
│   └── execution_agent.py   # Alpaca paper trading
│
├── consensus/
│   └── engine.py            # Weighted voting (adaptive)
│
├── memory/
│   └── store.py             # Hierarchical ticker/year/quarter
│
├── logs/
│   ├── audit.py             # JSONL decision logger
│   └── audit.jsonl          # Generated log file
│
├── config/
│   └── settings.py          # Centralized configuration
│
└── tests/
    └── test_agents.py       # Unit tests
```

---

## Step-by-Step Setup Guide

### Step 1 — Prerequisites

Make sure you have:
- **Python 3.10+** → `python --version`
- **Git** (optional)
- **~4GB free RAM** for phi3:mini

---

### Step 2 — Install Ollama

**macOS:**
```bash
brew install ollama
```

**Linux:**
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

**Windows:**  
Download the installer from [ollama.com](https://ollama.com)

---

### Step 3 — Pull the Model

```bash
ollama pull phi3:mini
```

This downloads ~2.2GB. Only needed once.

Verify it works:
```bash
ollama run phi3:mini "Say hello in one word"
```

---

### Step 4 — Clone / Download the Project

```bash
# If using git:
git clone <your-repo-url>
cd trademind

# Or just navigate to the folder:
cd trademind
```

---

### Step 5 — Run Automated Setup

```bash
python setup.py
```

This will:
- Install all Python packages from `requirements.txt`
- Create `.env` from the template
- Pull `phi3:mini` if Ollama is available
- Create `logs/` and `memory/` directories

---

### Step 6 — Configure API Keys (Optional but Recommended)

Edit `.env`:

```env
# Required for paper trading (free at alpaca.markets)
ALPACA_API_KEY=your_key_here
ALPACA_SECRET_KEY=your_secret_here

# Optional — for real news (100 free calls/day at newsapi.org)
NEWS_API_KEY=your_key_here
```

**Without keys:** The system still works fully.  
- No Alpaca → simulated trade execution  
- No NewsAPI → Yahoo Finance news (free, no key needed)

---

### Step 7 — Start Ollama Server

In a **separate terminal**, keep this running:

```bash
ollama serve
```

You should see: `Listening on 127.0.0.1:11434`

---

### Step 8 — Run TradeMind AI

**Interactive mode (recommended for beginners):**
```bash
python main.py
```

**Direct analysis:**
```bash
python main.py AAPL 5000
python main.py TSLA 2000
python main.py SPY 10000
```

**Check system health:**
```bash
python main.py --health
```

**View audit log:**
```bash
python main.py --audit
```

---

### Step 9 — Run Tests

```bash
python -m pytest tests/ -v
# or
python tests/test_agents.py
```

---

## Example Output

```
══════════════════════════════════════════════════════════
  TradeMind AI — Analyzing AAPL | $5,000
══════════════════════════════════════════════════════════

[Fundamental] Fetching data for AAPL...
[Technical]   Computing indicators for AAPL...
[Sentiment]   Analyzing news for AAPL...
[Risk]        Assessing risk for AAPL ($5,000)...
[Execution]   Evaluating order: HOLD AAPL $5,000

[Fundamental] BUY (0.78) — Low P/E and positive free cash flow support buying
[Technical]   NEUTRAL (0.52) — RSI at 48 with no clear trend confirmation
[Sentiment]   BUY (0.71) — Majority of recent headlines show positive sentiment
[Risk]        NEUTRAL (0.65) — Normal volatility, recommended size $4,500
[Execution]   NEUTRAL (0.70) — Ready. Daily trades used: 0/2

[Consensus] Buy=0.6195 | Sell=0.0 | Threshold=0.72 → HOLD

══════════════════════════════════════════════════════════
  DECISION SUMMARY — AAPL
══════════════════════════════════════════════════════════
Agent        Signal    Conf  Reasoning
-----------  -------   ----  --------------------------------------------------
Fundamental  BUY       0.78  Low P/E and positive free cash flow support buying
Technical    NEUTRAL   0.52  RSI at 48 with no clear trend confirmation
Sentiment    BUY       0.71  Majority of recent headlines show positive sentiment
Risk         NEUTRAL   0.65  Normal volatility, position sizing at $4,500
Execution    NEUTRAL   0.70  Ready. Daily trades used: 0/2

  Buy Score:  0.6195
  Sell Score: 0.0000
  Threshold:  0.72

  Final Decision: HOLD
  Total time: 8.3s
══════════════════════════════════════════════════════════
```

---

## Safety Features

| Feature | Detail |
|---------|--------|
| Paper trading only | No real money ever moves |
| Confidence threshold | Must reach 72% to trade |
| Risk agent veto | Can block any trade unconditionally |
| Daily trade limit | Max 2 trades per day |
| Max trade size | $10,000 per trade |
| Max portfolio % | 5% per stock |
| Full audit trail | Every decision logged to `logs/audit.jsonl` |

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `Connection refused` | Run `ollama serve` in a separate terminal |
| `Model not found` | Run `ollama pull phi3:mini` |
| `JSON parse error` | Normal on first runs — phi3:mini warms up. Retries automatically |
| Slow first run | FinBERT downloads ~400MB once. Subsequent runs are fast |
| `yfinance` returns empty | Market may be closed. Data still available for analysis |

---

## Adaptive Weights

Weights evolve based on agent accuracy. After a trade resolves:

```python
from consensus.engine import update_weights
update_weights("fundamental", was_correct=True)   # Agent gets more voting power
update_weights("sentiment", was_correct=False)     # Agent gets less voting power
```

Current weights are saved in `memory/adaptive_weights.json`.

---

## License

MIT — For educational and research purposes. **Not financial advice.**

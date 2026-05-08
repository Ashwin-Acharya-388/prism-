# TradeMind AI 🧠📈
### Samsung PRISM | OpenClaw Hackathon | Clash of the Claws
**Team**: RVCE_TradeMind | **Theme**: Productivity Platforms | **Deadline**: 8th May 2026

---

## What Is TradeMind?

TradeMind is a multi-agent autonomous financial decision system built natively on
the OpenClaw framework. Five specialized AI agents analyze a stock from different
angles — fundamentals, technicals, sentiment, risk, and execution readiness — then
vote using a weighted consensus mechanism. A trade only executes when combined
confidence exceeds 72%. All trading is paper-only (simulated money, zero risk).

---

## OpenClaw Integration Architecture

TradeMind is a native OpenClaw agent, not a Python script with an LLM bolted on.

```
OpenClaw Framework
─────────────────────────────────────────────────────────
SOUL.md      ──► Pi Engine (phi3:mini via Ollama)
HEARTBEAT.md ──► Background Daemon (morning scan, resets)
                        │
         ┌──────────────┼──────────────────┐
         ▼              ▼                  ▼
  Skill Execution Layer (TypeScript)
  fundamental.skill.md   technical.skill.md
  sentiment.skill.md     risk.skill.md
  consensus.skill.md     execution.skill.md
         │
         └──── subprocess ────────────────────────────┐
                                                      │
              openclaw_bridge.py (Python)             │
              --mode full|fundamental|technical|      │
                      sentiment|risk|execution|       │
                      heartbeat                       │
                    │                                 │
         ┌──────────┼──────────┐                     │
         ▼          ▼          ▼                     │
   Fundamental  Technical  Sentiment ← (parallel)    │
   yfinance     pandas-ta  ProsusAI/finbert           │
         │          │          │                     │
         └──────────┼──────────┘                     │
                    ▼                                │
             Risk Agent  Execution Agent             │
             VaR+Veto    Alpaca Paper API            │
                    ▼                                │
           Consensus Engine                         │
           Weighted Voting (YAML weights)            │
           Threshold: 0.72                          │
                    │                                │
         ┌──────────┴──────────┐                    │
         ▼                     ▼                    │
    memory/               logs/audit.jsonl          │
    adaptive_weights.yaml                           │
    {ticker}/{year}/Q{n}/manifest.md ───────────────┘
```

### What Makes This Novel

1. **SOUL.md as behavioral contract** — TradeMind's risk-first personality is enforced
   at the Pi Engine level. The LLM cannot override it through prompt injection.

2. **HEARTBEAT.md for proactive intelligence** — TradeMind scans the watchlist every
   morning autonomously — no user prompt needed. Pure agent behavior.

3. **Skill.md files as API contracts** — Each agent is a documented, discoverable
   skill. TypeScript skill layer and Python agents are cleanly separated.

4. **YAML memory for inspectability** — Weights, watchlists, trade counts are plain
   YAML. A human can read and edit system state without running any code.
   This is OpenClaw's core design philosophy.

5. **openclaw_bridge.py as the seam** — One Python file is the entire integration
   point. Easy to test, easy to debug, clean separation of concerns.

6. **Adaptive weights** — Agent voting power evolves based on historical accuracy,
   stored in `memory/adaptive_weights.yaml` — readable by OpenClaw at any time.

---

## Project Structure

```
trademind/
├── SOUL.md                     OpenClaw personality + behavioral rules
├── HEARTBEAT.md                Proactive daemon task definitions
├── openclaw_bridge.py          OpenClaw <-> Python integration bridge
├── requirements.txt            Python dependencies
├── ai_disclosure.md            Samsung PRISM AI disclosure
│
├── skills/                     OpenClaw Skill definitions
│   ├── fundamental.skill.md
│   ├── technical.skill.md
│   ├── sentiment.skill.md
│   ├── risk.skill.md
│   ├── consensus.skill.md
│   └── execution.skill.md
│
├── agents/                     Python agent implementations
│   ├── ollama_client.py        phi3:mini via Ollama (JSON mode)
│   ├── fundamental_agent.py    yfinance: P/E, FCF, ROE, debt
│   ├── technical_agent.py      pandas-ta: RSI, MACD, BB, EMA
│   ├── sentiment_agent.py      ProsusAI/finbert + Yahoo news
│   ├── risk_agent.py           VaR, volatility, hard veto
│   └── execution_agent.py      Alpaca paper trading
│
├── consensus/
│   └── engine.py               Weighted voting + YAML weight I/O
│
├── memory/                     OpenClaw plain-text memory
│   ├── adaptive_weights.yaml   Live agent weights (editable)
│   ├── watchlist.yaml          Morning scan tickers (editable)
│   ├── trade_counter.yaml      Daily trade tracking
│   ├── audit.jsonl             Full decision log
│   └── {ticker}/{year}/Q{n}/
│       ├── decision_*.json     Full decision records
│       └── manifest.md         OpenClaw reads this first
│
├── logs/audit.py               Audit logger
├── config/settings.py          Central config from .env
└── tests/test_agents.py        Unit tests
```

---

## Setup Instructions

### Step 1 — Install OpenClaw

```bash
curl -fsSL https://openclaw.ai/install.sh | bash
# Requires Node.js >= 22
openclaw onboard --install-daemon
```

### Step 2 — Install Ollama and pull phi3:mini

```bash
# macOS
brew install ollama
# Linux
curl -fsSL https://ollama.com/install.sh | sh

ollama pull phi3:mini
```

### Step 3 — Install Python dependencies

```bash
pip install -r requirements.txt
```

### Step 4 — Configure API keys

```bash
cp .env.example .env
# Edit .env with your keys:
# ALPACA_API_KEY=...    (free paper trading at alpaca.markets)
# ALPACA_SECRET_KEY=...
# NEWS_API_KEY=...      (optional, free at newsapi.org)
```

### Step 5 — Start Ollama server

```bash
# Keep this terminal open
ollama serve
```

### Step 6 — Run with OpenClaw

```bash
openclaw add-agent --soul SOUL.md --heartbeat HEARTBEAT.md --skills skills/
openclaw start

openclaw ask "Should I buy AAPL with $5000?"
openclaw ask "Full analysis on NVDA with $3000"
openclaw ask "Technical picture for TSLA?"
```

### Step 7 — Run tests

```bash
python tests/test_agents.py
```

---

## Safety Features

| Feature | Detail |
|---------|--------|
| Paper trading only | No real money, ever |
| Confidence threshold | 72% weighted consensus required |
| Risk agent veto | Absolute override — unconditional |
| Daily trade limit | 2 trades max (YAML counter) |
| Max trade size | $10,000 per order |
| Max portfolio per stock | 5% |
| Full audit trail | Every decision in audit.jsonl |
| Plain-text memory | All state readable without code |

# 🧠 TradeMind AI: Multi-Agent Financial Intelligence

TradeMind AI is a professional-grade, multi-agent financial decision system built to run locally and autonomously via the **OpenClaw** framework. It simulates a Wall Street trading desk by coordinating specialized AI agents to analyze stocks through news sentiment, technical indicators, and fundamental metrics.

---

## 🚀 Key Features

*   **🕵️ Multi-Agent Orchestration**: Five distinct agents (Fundamental, Technical, Sentiment, Risk, Execution) collaborate on every trade decision.
*   **🌐 Real-Time Web News Scraper**: Custom scraper fetches headlines from Google News, Yahoo Finance, and Finviz in parallel—no expensive API keys required.
*   **🤖 Local Intelligence**: Powered by **Ollama (phi3:mini)** and **FinBERT**. All analysis stays 100% private on your hardware.
*   **🛡️ Autonomous Risk Guardrails**: Built-in Value-at-Risk (VaR) calculations and hard-coded volatility vetoes to protect your capital.
*   **⚖️ Weighted Consensus Engine**: Logic-driven scoring with adaptive weights that "learn" from past trade accuracy.
*   **📈 OpenClaw Integration**: Full support for OpenClaw skills and Heartbeat, enabling automated morning watchlist scans.

---

## 🏗 Architecture & Methodology

TradeMind operates on a **Sequential Agent Pipeline**:

1.  **Data Ingestion**: Scrapers and APIs pull live news, prices, and financial statements.
2.  **Specialist Analysis**:
    *   **Sentiment**: FinBERT processes news headlines for market mood.
    *   **Technical**: Math-driven RSI, MACD, and EMA cross-over analysis.
    *   **Fundamental**: Balance sheet health and valuation check.
    *   **Risk**: Computes position sizing and issues vetoes on extreme volatility.
3.  **Consensus Core**: Signals are aggregated using a weighted voting system. A trade is only authorized if the **Confidence Score exceeds 0.72**.
4.  **Audit & Memory**: Every decision is logged to `internal_memory/` to improve future weight distribution.

---

## 🛠 Setup & Installation

### 1. Prerequisites
*   Python 3.9+
*   [Ollama](https://ollama.com/) (installed and running)
*   [OpenClaw CLI](https://openclaw.ai/)

### 2. Install Dependencies
```bash
cd "claude  trademind"
pip install -r requirements.txt
pip install beautifulsoup4 feedparser lxml
```

### 3. Configure AI Models
```bash
ollama pull phi3:mini
```

### 4. Set Environment Variables
Copy `.env` and add your Alpaca keys for paper trading (optional):
```bash
ALPACA_API_KEY=your_key
ALPACA_SECRET_KEY=your_secret
```

---

## 💻 Usage

### Standalone CLI
Run a direct analysis from your terminal:
```bash
# Analyze Apple for an $8,000 position
python main.py AAPL 8000

# View recent decision audit log
python main.py --audit

# Interactive mode
python main.py
```

### Via OpenClaw Dashboard
Simply ask the OpenClaw agent:
> *"Run a full analysis on NVDA for $5000"*

---

## 📁 Project Structure

```text
├── agents/              # The AI "Specialists" (Sentiment, Risk, etc.)
├── consensus/           # The weighted voting engine
├── internal_memory/     # Long-term history and adaptive weights
├── scrapers/            # Real-time multi-source news scrapers
├── logs/                # Audit trails and decision logs
├── main.py              # CLI Entry point
└── openclaw_bridge.py   # Gateway to OpenClaw Skills
```

---

## ⚠️ Disclaimer
TradeMind AI is for **educational and research purposes only**. It does not constitute financial advice. Always use "Simulation Mode" or Alpaca "Paper Trading" before considering live deployment.

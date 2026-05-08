"""
agents/sentiment_agent.py
News sentiment analysis using FinBERT (fine-tuned for finance).
Falls back to zero-shot FinBERT, then to Ollama if model unavailable.
"""

import os
import requests
from colorama import Fore, Style
from agents.ollama_client import ask_json
from config.settings import NEWS_API_KEY

# Try importing transformers (optional heavy dependency)
try:
    from transformers import pipeline, AutoTokenizer, AutoModelForSequenceClassification
    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False

FINBERT_MODEL = "ProsusAI/finbert"
_sentiment_pipeline = None   # Lazy-loaded singleton


SYSTEM_PROMPT = """You are a financial news sentiment analysis agent.
You receive news headlines about a stock and must return a sentiment signal.
Respond ONLY with valid JSON in exactly this format:
{
  "signal": "BUY" | "SELL" | "NEUTRAL",
  "confidence": <float 0.0-1.0>,
  "reasoning": "<one sentence summarizing the news sentiment>"
}
No extra text. No markdown. Only the JSON object."""


def _load_finbert():
    """Lazy-load FinBERT pipeline (downloads ~400MB first time)."""
    global _sentiment_pipeline
    if _sentiment_pipeline is None and HAS_TRANSFORMERS:
        print(f"{Fore.YELLOW}[Sentiment] Loading FinBERT (first time may take ~60s)...{Style.RESET_ALL}")
        try:
            _sentiment_pipeline = pipeline(
                "text-classification",
                model=FINBERT_MODEL,
                tokenizer=FINBERT_MODEL,
                max_length=512,
                truncation=True,
            )
            print(f"{Fore.GREEN}[Sentiment] FinBERT loaded successfully.{Style.RESET_ALL}")
        except Exception as e:
            print(f"{Fore.YELLOW}[Sentiment] FinBERT load failed: {e}. Will use Ollama.{Style.RESET_ALL}")
    return _sentiment_pipeline


def _fetch_news(ticker: str, company_name: str = "") -> list[str]:
    """Fetch recent news headlines for a ticker."""
    headlines = []
    query = company_name or ticker

    # Try NewsAPI
    if NEWS_API_KEY and NEWS_API_KEY != "your_newsapi_key_here":
        try:
            url = "https://newsapi.org/v2/everything"
            params = {
                "q":        f"{query} stock",
                "language": "en",
                "sortBy":   "publishedAt",
                "pageSize": 10,
                "apiKey":   NEWS_API_KEY,
            }
            r = requests.get(url, params=params, timeout=10)
            data = r.json()
            headlines = [
                a["title"] for a in data.get("articles", [])
                if a.get("title") and "[Removed]" not in a["title"]
            ][:10]
            print(f"{Fore.CYAN}[Sentiment] Fetched {len(headlines)} headlines from NewsAPI{Style.RESET_ALL}")
        except Exception as e:
            print(f"{Fore.YELLOW}[Sentiment] NewsAPI error: {e}{Style.RESET_ALL}")

    # If no NewsAPI or it failed, use free Yahoo Finance news via yfinance
    if not headlines:
        try:
            import yfinance as yf
            stock = yf.Ticker(ticker)
            news_items = stock.news or []
            headlines = [
                item.get("content", {}).get("title", "")
                for item in news_items[:10]
                if item.get("content", {}).get("title")
            ]
            if not headlines:
                # Older yfinance format
                headlines = [
                    item.get("title", "")
                    for item in news_items[:10]
                    if item.get("title")
                ]
            print(f"{Fore.CYAN}[Sentiment] Fetched {len(headlines)} headlines from Yahoo Finance{Style.RESET_ALL}")
        except Exception as e:
            print(f"{Fore.YELLOW}[Sentiment] Yahoo news error: {e}{Style.RESET_ALL}")

    return [h for h in headlines if h]


def _finbert_score(headlines: list[str]) -> tuple[str, float]:
    """Run FinBERT on headlines and aggregate scores."""
    pipe = _load_finbert()
    if pipe is None:
        return None, None

    label_map = {"positive": 1, "negative": -1, "neutral": 0}
    scores = []

    for h in headlines[:8]:  # Cap at 8 to keep latency reasonable
        try:
            result = pipe(h[:512])[0]
            label = result["label"].lower()
            score = result["score"]
            numeric = label_map.get(label, 0) * score
            scores.append(numeric)
        except Exception:
            continue

    if not scores:
        return None, None

    avg = sum(scores) / len(scores)

    if avg > 0.15:
        return "BUY", min(0.5 + abs(avg) * 0.6, 0.92)
    elif avg < -0.15:
        return "SELL", min(0.5 + abs(avg) * 0.6, 0.92)
    return "NEUTRAL", 0.45


def run(ticker: str, company_name: str = "") -> dict:
    """
    Run sentiment analysis on a ticker.
    Pipeline: FinBERT → Ollama fallback
    Returns: {signal, confidence, reasoning, headlines_analyzed}
    """
    print(f"{Fore.CYAN}[Sentiment] Analyzing news for {ticker}...{Style.RESET_ALL}")

    headlines = _fetch_news(ticker, company_name)

    if not headlines:
        return {
            "signal": "NEUTRAL",
            "confidence": 0.35,
            "reasoning": "No news headlines found for sentiment analysis",
            "headlines_analyzed": 0
        }

    # Try FinBERT first
    finbert_signal, finbert_conf = _finbert_score(headlines)

    # Build Ollama prompt regardless (for reasoning text)
    user_prompt = f"""
Ticker: {ticker}
Recent news headlines:
{chr(10).join(f"- {h}" for h in headlines[:8])}

FinBERT sentiment signal: {finbert_signal} (confidence: {finbert_conf})

Based on this news, what is the market sentiment signal?
"""
    try:
        result = ask_json(SYSTEM_PROMPT, user_prompt)

        # Prefer FinBERT signal for accuracy, use Ollama for reasoning
        if finbert_signal:
            result["signal"]     = finbert_signal
            result["confidence"] = finbert_conf
        else:
            if result.get("signal") not in ("BUY", "SELL", "NEUTRAL"):
                result["signal"] = "NEUTRAL"
            result["confidence"] = float(result.get("confidence", 0.4))

        result["headlines_analyzed"] = len(headlines)

        print(f"{Fore.GREEN}[Sentiment] {result['signal']} ({result['confidence']:.2f}) — {result['reasoning']}{Style.RESET_ALL}")
        return result

    except Exception as e:
        print(f"{Fore.RED}[Sentiment] Ollama error: {e}{Style.RESET_ALL}")
        signal = finbert_signal or "NEUTRAL"
        conf   = finbert_conf or 0.35
        return {
            "signal":             signal,
            "confidence":         conf,
            "reasoning":          f"Sentiment based on FinBERT analysis of {len(headlines)} headlines",
            "headlines_analyzed": len(headlines)
        }

"""
scrapers/news_scraper.py
══════════════════════════════════════════════════════════════
Multi-source financial news scraper for TradeMind AI.
Fetches real-time headlines from free public sources — no API keys needed.

Sources:
  1. Google News RSS     — broad coverage, always available
  2. Yahoo Finance RSS   — finance-focused headlines
  3. Finviz News         — curated financial news per ticker
  4. MarketWatch RSS     — market commentary and analysis

All sources are scraped in parallel for speed.
══════════════════════════════════════════════════════════════
"""

import re
import time
import hashlib
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

try:
    import feedparser
    HAS_FEEDPARSER = True
except ImportError:
    HAS_FEEDPARSER = False


# ── Constants ─────────────────────────────────────────────────
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
HEADERS = {"User-Agent": USER_AGENT}
REQUEST_TIMEOUT = 12  # seconds per source
MAX_HEADLINE_AGE_DAYS = 3
MAX_HEADLINES_PER_SOURCE = 10


def _clean_headline(text: str) -> str:
    """Strip HTML tags, extra whitespace, and common junk from headlines."""
    if not text:
        return ""
    # Remove HTML tags
    text = re.sub(r"<[^>]+>", "", text)
    # Remove source attribution like "- Reuters" at end
    text = re.sub(r"\s*[-–—]\s*(Reuters|AP|Bloomberg|CNBC|MarketWatch)\s*$", "", text)
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _headline_hash(text: str) -> str:
    """Generate a short hash for deduplication."""
    normalized = re.sub(r"[^a-z0-9]", "", text.lower())
    return hashlib.md5(normalized.encode()).hexdigest()[:12]


def _is_relevant(headline: str, ticker: str) -> bool:
    """Quick relevance check — filter out totally unrelated headlines."""
    if not headline or len(headline) < 15:
        return False
    # Filter out common junk
    junk_patterns = [
        r"^\[removed\]$",
        r"^subscribe",
        r"^sign up",
        r"^advertisement",
        r"^sponsored",
    ]
    lower = headline.lower()
    for pattern in junk_patterns:
        if re.match(pattern, lower):
            return False
    return True


# ══════════════════════════════════════════════════════════════
# Source 1: Google News RSS
# ══════════════════════════════════════════════════════════════

def _fetch_google_news(ticker: str, company_name: str = "") -> list[dict]:
    """Fetch headlines from Google News RSS feed."""
    if not HAS_FEEDPARSER:
        return []

    headlines = []
    query = f"{ticker} stock"
    if company_name:
        query = f"{company_name} {ticker} stock"

    url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"

    try:
        feed = feedparser.parse(url)
        for entry in feed.entries[:MAX_HEADLINES_PER_SOURCE]:
            title = _clean_headline(entry.get("title", ""))
            if _is_relevant(title, ticker):
                pub_date = entry.get("published_parsed")
                dt = datetime(*pub_date[:6]) if pub_date else datetime.now()
                headlines.append({
                    "title": title,
                    "source": "Google News",
                    "url": entry.get("link", ""),
                    "published": dt.isoformat(),
                })
    except Exception as e:
        print(f"[Scraper] Google News error: {e}")

    return headlines


# ══════════════════════════════════════════════════════════════
# Source 2: Yahoo Finance RSS
# ══════════════════════════════════════════════════════════════

def _fetch_yahoo_rss(ticker: str) -> list[dict]:
    """Fetch headlines from Yahoo Finance RSS feed."""
    if not HAS_FEEDPARSER:
        return []

    headlines = []
    url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US"

    try:
        feed = feedparser.parse(url)
        for entry in feed.entries[:MAX_HEADLINES_PER_SOURCE]:
            title = _clean_headline(entry.get("title", ""))
            if _is_relevant(title, ticker):
                pub_date = entry.get("published_parsed")
                dt = datetime(*pub_date[:6]) if pub_date else datetime.now()
                headlines.append({
                    "title": title,
                    "source": "Yahoo Finance RSS",
                    "url": entry.get("link", ""),
                    "published": dt.isoformat(),
                })
    except Exception as e:
        print(f"[Scraper] Yahoo RSS error: {e}")

    return headlines


# ══════════════════════════════════════════════════════════════
# Source 3: Finviz News
# ══════════════════════════════════════════════════════════════

def _fetch_finviz(ticker: str) -> list[dict]:
    """Scrape news headlines from Finviz ticker page."""
    headlines = []
    url = f"https://finviz.com/quote.ashx?t={ticker}&ty=c&p=d&b=1"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return []

        soup = BeautifulSoup(resp.text, "html.parser")

        # Finviz news table has id="news-table"
        news_table = soup.find("table", {"id": "news-table"})
        if not news_table:
            # Try alternative selector
            news_table = soup.find("table", class_="fullview-news-outer")

        if not news_table:
            return []

        rows = news_table.find_all("tr")
        for row in rows[:MAX_HEADLINES_PER_SOURCE]:
            # Each row has a <td> with date/time and an <a> with the headline
            link = row.find("a")
            if not link:
                continue
            title = _clean_headline(link.get_text())
            if _is_relevant(title, ticker):
                headlines.append({
                    "title": title,
                    "source": "Finviz",
                    "url": link.get("href", ""),
                    "published": datetime.now().isoformat(),
                })

    except Exception as e:
        print(f"[Scraper] Finviz error: {e}")

    return headlines


# ══════════════════════════════════════════════════════════════
# Source 4: MarketWatch RSS
# ══════════════════════════════════════════════════════════════

def _fetch_marketwatch_rss(ticker: str) -> list[dict]:
    """Fetch headlines from MarketWatch RSS feed."""
    if not HAS_FEEDPARSER:
        return []

    headlines = []
    url = f"https://feeds.marketwatch.com/marketwatch/StockstoWatch/"

    try:
        feed = feedparser.parse(url)
        ticker_upper = ticker.upper()

        for entry in feed.entries[:20]:  # Check more entries since we filter
            title = _clean_headline(entry.get("title", ""))
            summary = entry.get("summary", "")

            # Only include if ticker is mentioned in title or summary
            if ticker_upper in title.upper() or ticker_upper in summary.upper():
                if _is_relevant(title, ticker):
                    pub_date = entry.get("published_parsed")
                    dt = datetime(*pub_date[:6]) if pub_date else datetime.now()
                    headlines.append({
                        "title": title,
                        "source": "MarketWatch",
                        "url": entry.get("link", ""),
                        "published": dt.isoformat(),
                    })

        # If nothing ticker-specific, get general market headlines
        if not headlines:
            for entry in feed.entries[:5]:
                title = _clean_headline(entry.get("title", ""))
                if _is_relevant(title, ticker):
                    headlines.append({
                        "title": title,
                        "source": "MarketWatch (general)",
                        "url": entry.get("link", ""),
                        "published": datetime.now().isoformat(),
                    })

    except Exception as e:
        print(f"[Scraper] MarketWatch error: {e}")

    return headlines


# ══════════════════════════════════════════════════════════════
# Main Scraper — Parallel Multi-Source
# ══════════════════════════════════════════════════════════════

def scrape_news(ticker: str, company_name: str = "", max_headlines: int = 25) -> list[dict]:
    """
    Scrape financial news from multiple sources in parallel.

    Args:
        ticker:       Stock ticker symbol (e.g. "AAPL")
        company_name: Full company name for better matching (optional)
        max_headlines: Maximum number of deduplicated headlines to return

    Returns:
        List of dicts with keys: title, source, url, published
        Sorted by source priority, deduplicated by content hash.
    """
    ticker = ticker.upper()
    all_headlines = []

    # Run all scrapers in parallel
    scrapers = {
        "google_news": (_fetch_google_news, (ticker, company_name)),
        "yahoo_rss":   (_fetch_yahoo_rss, (ticker,)),
        "finviz":      (_fetch_finviz, (ticker,)),
        "marketwatch": (_fetch_marketwatch_rss, (ticker,)),
    }

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {
            executor.submit(fn, *args): name
            for name, (fn, args) in scrapers.items()
        }

        for future in as_completed(futures):
            source_name = futures[future]
            try:
                results = future.result()
                all_headlines.extend(results)
                if results:
                    print(f"[Scraper] {source_name}: {len(results)} headlines")
            except Exception as e:
                print(f"[Scraper] {source_name} failed: {e}")

    # Deduplicate by content hash
    seen_hashes = set()
    unique = []
    for h in all_headlines:
        h_hash = _headline_hash(h["title"])
        if h_hash not in seen_hashes:
            seen_hashes.add(h_hash)
            unique.append(h)

    # Sort: prioritize finance-specific sources
    source_priority = {
        "Finviz": 0,
        "Yahoo Finance RSS": 1,
        "Google News": 2,
        "MarketWatch": 3,
        "MarketWatch (general)": 4,
    }
    unique.sort(key=lambda h: source_priority.get(h["source"], 5))

    result = unique[:max_headlines]

    print(f"[Scraper] Total: {len(result)} unique headlines from {len(set(h['source'] for h in result))} sources")
    return result


def get_headline_texts(ticker: str, company_name: str = "", max_headlines: int = 25) -> list[str]:
    """
    Convenience function — returns just the headline strings.
    This is what the sentiment agent calls.
    """
    headlines = scrape_news(ticker, company_name, max_headlines)
    return [h["title"] for h in headlines]


# ── CLI test ──────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    ticker = sys.argv[1] if len(sys.argv) > 1 else "AAPL"
    print(f"\n{'═'*60}")
    print(f"  Scraping news for {ticker}...")
    print(f"{'═'*60}\n")

    headlines = scrape_news(ticker)
    for i, h in enumerate(headlines, 1):
        print(f"  {i:2d}. [{h['source']:20s}] {h['title']}")

    print(f"\n{'═'*60}")
    print(f"  Total: {len(headlines)} headlines")
    print(f"{'═'*60}\n")

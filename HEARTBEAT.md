# HEARTBEAT.md — TradeMind Proactive Tasks

## Schedule

Run the following tasks automatically on the background daemon loop.
OpenClaw reads this file and executes tasks at the defined intervals.

---

## Task 1: Morning Watchlist Scan

**Trigger**: Every day at 09:35 IST (market open + 5 min buffer)
**Cron**: `35 4 * * 1-5`  (UTC, weekdays only)

**What to do**:

1. Read tickers from `memory/watchlist.yaml`
2. For each ticker in the watchlist:
   a. Run `python openclaw_bridge.py --ticker <TICKER> --amount 1000 --mode full`
   b. Parse the JSON result
   c. Log the result to `memory/audit.jsonl`
   d. Save decision to `memory/{ticker}/{year}/Q{n}/`
3. If any ticker returns `decision: EXECUTE`:
   - Print a prominent console alert:
     `🚨 TRADEMIND ALERT: {ticker} hit EXECUTE threshold (buy_score={score})`
   - Log the alert to `memory/alerts.yaml` with timestamp
4. Print a daily summary table of all ticker scans to console

**Sample output**:
```
═══════════════════════════════════════════
  TradeMind Morning Scan — 2026-05-03
═══════════════════════════════════════════
  AAPL   → HOLD   (buy=0.61, threshold=0.72)
  TSLA   → HOLD   (buy=0.58, threshold=0.72)
  NVDA   → HOLD   (buy=0.69, threshold=0.72)
  SPY    → HOLD   (buy=0.55, threshold=0.72)
═══════════════════════════════════════════
  No EXECUTE signals today.
```

---

## Task 2: Weekly Weight Review

**Trigger**: Every Sunday at 08:00 IST
**Cron**: `30 2 * * 0`

**What to do**:

1. Read `memory/adaptive_weights.yaml`
2. Read last 7 days of `memory/audit.jsonl`
3. Print a weight review summary showing current weights per agent
4. Remind user: "Run `update-weights` command after reviewing trade outcomes"

---

## Task 3: Daily Trade Counter Reset

**Trigger**: Every day at 00:01 IST
**Cron**: `31 18 * * *` (UTC)

**What to do**:

1. Reset `memory/trade_counter.yaml` — set count to 0 for today's date
2. Log reset to `memory/audit.jsonl` as `{"type": "counter_reset", "date": "<today>"}`

---

## Task 4: Memory Manifest Refresh

**Trigger**: Every Sunday at 09:00 IST
**Cron**: `30 3 * * 0`

**What to do**:

1. For each ticker folder in `memory/`:
   a. Read all decision JSON files in current quarter folder
   b. Regenerate `manifest.md` with updated summary table
2. Print: `Memory manifests refreshed for {n} tickers`

"""
logs/audit.py
Structured audit logger. Every decision is permanently recorded.
Format: JSONL (one JSON object per line) — easy to grep and analyze.
"""

import json
from datetime import datetime
from pathlib import Path

LOG_DIR  = Path(__file__).parent
AUDIT_LOG = LOG_DIR / "audit.jsonl"


def log(ticker: str, amount: float, agent_results: dict, consensus: dict, execution_result: dict):
    """
    Write a full audit record for one decision cycle.
    Each line in audit.jsonl is a complete self-contained record.
    """
    LOG_DIR.mkdir(exist_ok=True)

    record = {
        "timestamp":        datetime.now().isoformat(),
        "ticker":           ticker,
        "amount":           amount,
        "agents": {
            name: {
                "signal":     r.get("signal"),
                "confidence": r.get("confidence"),
                "reasoning":  r.get("reasoning"),
            }
            for name, r in agent_results.items()
        },
        "consensus": {
            "decision":    consensus.get("decision"),
            "buy_score":   consensus.get("buy_score"),
            "sell_score":  consensus.get("sell_score"),
            "threshold":   consensus.get("threshold"),
            "veto_active": consensus.get("veto_active"),
            "veto_reason": consensus.get("veto_reason"),
        },
        "execution": {
            "order_id":  execution_result.get("order_id"),
            "simulated": execution_result.get("simulated"),
            "reasoning": execution_result.get("reasoning"),
        },
        "weights": consensus.get("weights_used", {}),
    }

    with open(AUDIT_LOG, "a") as f:
        f.write(json.dumps(record) + "\n")


def tail(n: int = 5) -> list[dict]:
    """Return the last n audit records."""
    if not AUDIT_LOG.exists():
        return []
    lines = AUDIT_LOG.read_text().strip().splitlines()
    return [json.loads(l) for l in lines[-n:] if l.strip()]


def print_latest(n: int = 3):
    """Pretty-print the last n decisions."""
    from colorama import Fore, Style
    records = tail(n)
    if not records:
        print("No audit records yet.")
        return

    for r in records:
        print(f"\n{'─'*60}")
        print(f"  {Fore.CYAN}{r['timestamp']}{Style.RESET_ALL} | {r['ticker']} | ${r['amount']:,.0f}")
        print(f"  Decision: {Fore.GREEN if r['consensus']['decision'] == 'EXECUTE' else Fore.YELLOW}"
              f"{r['consensus']['decision']}{Style.RESET_ALL} "
              f"(buy={r['consensus']['buy_score']:.3f}, threshold={r['consensus']['threshold']})")
        if r['consensus']['veto_active']:
            print(f"  {Fore.RED}VETO: {r['consensus']['veto_reason']}{Style.RESET_ALL}")
        print(f"  Agents:")
        for name, v in r["agents"].items():
            color = Fore.GREEN if v["signal"] == "BUY" else (Fore.RED if v["signal"] == "SELL" else Fore.WHITE)
            print(f"    {name:12s} → {color}{v['signal']:7s}{Style.RESET_ALL} ({v['confidence']:.2f}) {v['reasoning'][:60]}")

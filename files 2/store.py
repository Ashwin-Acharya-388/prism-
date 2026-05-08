"""
memory/store.py
Hierarchical memory system for TradeMind AI.
Structure: memory/{ticker}/{year}/{quarter}/
Each folder has a manifest.md summarizing contents.
Inspired by healthcare RAG research → 2.2x precision improvement.
"""

import json
from datetime import datetime
from pathlib import Path
from colorama import Fore, Style

BASE = Path(__file__).parent.parent / "memory"


def _quarter(dt: datetime) -> str:
    return f"Q{((dt.month - 1) // 3) + 1}"


def _paths(ticker: str, dt: datetime) -> tuple[Path, Path]:
    """Return (folder_path, manifest_path) for a given ticker and date."""
    folder   = BASE / ticker.upper() / str(dt.year) / _quarter(dt)
    manifest = folder / "manifest.md"
    return folder, manifest


def _update_manifest(folder: Path, manifest: Path, entry_file: Path, summary: str):
    """Append a summary line to the manifest."""
    folder.mkdir(parents=True, exist_ok=True)
    lines = manifest.read_text().splitlines() if manifest.exists() else [
        f"# {folder.parent.parent.name} Memory — {folder.parent.name} {folder.name}",
        "| Timestamp | File | Signal | Summary |",
        "|-----------|------|--------|---------|",
    ]
    ts   = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines.append(f"| {ts} | {entry_file.name} | — | {summary[:80]} |")
    manifest.write_text("\n".join(lines) + "\n")


def save_decision(ticker: str, decision_data: dict) -> Path:
    """
    Persist a full decision record to the hierarchical store.
    Returns the path of the saved file.
    """
    dt     = datetime.now()
    folder, manifest = _paths(ticker, dt)
    folder.mkdir(parents=True, exist_ok=True)

    filename = f"decision_{dt.strftime('%Y%m%d_%H%M%S')}.json"
    fpath    = folder / filename

    record = {
        "ticker":    ticker,
        "timestamp": dt.isoformat(),
        "quarter":   _quarter(dt),
        **decision_data,
    }
    fpath.write_text(json.dumps(record, indent=2))

    summary = (
        f"Decision={decision_data.get('consensus', {}).get('decision', '?')} | "
        f"BuyScore={decision_data.get('consensus', {}).get('buy_score', 0):.3f}"
    )
    _update_manifest(folder, manifest, fpath, summary)
    print(f"{Fore.CYAN}[Memory] Saved to {fpath.relative_to(BASE.parent)}{Style.RESET_ALL}")
    return fpath


def load_recent(ticker: str, limit: int = 5) -> list[dict]:
    """
    Load the most recent decisions for a ticker.
    Reads manifests first → drills down only when needed.
    """
    ticker_dir = BASE / ticker.upper()
    if not ticker_dir.exists():
        return []

    # Collect all decision files sorted newest first
    files = sorted(
        ticker_dir.rglob("decision_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    results = []
    for f in files[:limit]:
        try:
            results.append(json.loads(f.read_text()))
        except Exception:
            continue
    return results


def get_manifest_summary(ticker: str) -> str:
    """
    Return a human-readable summary from manifests.
    LLM reads this first to avoid loading all raw data.
    """
    ticker_dir = BASE / ticker.upper()
    if not ticker_dir.exists():
        return f"No memory found for {ticker}."

    manifests = sorted(ticker_dir.rglob("manifest.md"), reverse=True)
    if not manifests:
        return f"Memory folder exists for {ticker} but no manifests yet."

    lines = [f"## Memory Summary for {ticker.upper()}"]
    for m in manifests[:3]:   # Last 3 quarters
        lines.append(f"\n### {m.parent.parent.name}/{m.parent.name}")
        lines.append(m.read_text())

    return "\n".join(lines)

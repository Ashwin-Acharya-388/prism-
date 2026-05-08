"""
consensus/engine.py
Weighted voting consensus engine.
- Applies agent weights to confidence scores
- Enforces 0.72 threshold
- Supports adaptive weight evolution (based on historical accuracy)
- Risk agent veto is absolute
"""

import json
from pathlib import Path
from colorama import Fore, Style
from config.settings import AGENT_WEIGHTS, CONFIDENCE_THRESHOLD

WEIGHTS_FILE = Path(__file__).parent.parent / "memory" / "adaptive_weights.json"


def _load_weights() -> dict:
    """Load adaptive weights, falling back to defaults."""
    if WEIGHTS_FILE.exists():
        try:
            stored = json.loads(WEIGHTS_FILE.read_text())
            # Validate keys match expected agents
            if set(stored.keys()) == set(AGENT_WEIGHTS.keys()):
                return stored
        except Exception:
            pass
    return dict(AGENT_WEIGHTS)


def _save_weights(weights: dict):
    WEIGHTS_FILE.parent.mkdir(exist_ok=True)
    WEIGHTS_FILE.write_text(json.dumps(weights, indent=2))


def _normalize_weights(weights: dict) -> dict:
    """Ensure weights sum to 1.0."""
    total = sum(weights.values())
    return {k: round(v / total, 4) for k, v in weights.items()}


def update_weights(agent_name: str, was_correct: bool):
    """
    Adaptive weight update after a trade outcome is known.
    Called externally after trade result is available.
    """
    weights = _load_weights()
    lr = 0.02  # Learning rate — small to avoid instability

    if was_correct:
        weights[agent_name] = min(weights[agent_name] + lr, 0.50)
    else:
        weights[agent_name] = max(weights[agent_name] - lr, 0.05)

    weights = _normalize_weights(weights)
    _save_weights(weights)
    print(f"{Fore.CYAN}[Consensus] Weights updated: {weights}{Style.RESET_ALL}")


def run(agent_results: dict) -> dict:
    """
    Compute weighted consensus from all five agent results.

    agent_results: {
        "fundamental": {signal, confidence, reasoning, ...},
        "technical":   {signal, confidence, reasoning, ...},
        "sentiment":   {signal, confidence, reasoning, ...},
        "risk":        {signal, confidence, veto, veto_reason, ...},
        "execution":   {signal, confidence, can_execute, ...},
    }

    Returns: {
        decision: EXECUTE | HOLD,
        buy_score: float,
        sell_score: float,
        threshold: float,
        weights_used: dict,
        veto_active: bool,
        veto_reason: str | None,
        individual_votes: dict,
    }
    """
    weights = _normalize_weights(_load_weights())

    # ── Hard check: Risk veto ─────────────────────────────
    risk = agent_results.get("risk", {})
    if risk.get("veto"):
        print(f"{Fore.RED}[Consensus] RISK VETO ACTIVE → HOLD{Style.RESET_ALL}")
        return {
            "decision":       "HOLD",
            "buy_score":      0.0,
            "sell_score":     0.0,
            "threshold":      CONFIDENCE_THRESHOLD,
            "weights_used":   weights,
            "veto_active":    True,
            "veto_reason":    risk.get("veto_reason"),
            "individual_votes": _summarize_votes(agent_results),
        }

    # ── Hard check: Execution readiness ──────────────────
    execution = agent_results.get("execution", {})
    if not execution.get("can_execute", True):
        print(f"{Fore.YELLOW}[Consensus] Execution blocked → HOLD{Style.RESET_ALL}")
        return {
            "decision":       "HOLD",
            "buy_score":      0.0,
            "sell_score":     0.0,
            "threshold":      CONFIDENCE_THRESHOLD,
            "weights_used":   weights,
            "veto_active":    False,
            "veto_reason":    execution.get("reasoning"),
            "individual_votes": _summarize_votes(agent_results),
        }

    # ── Weighted voting ───────────────────────────────────
    buy_score  = 0.0
    sell_score = 0.0

    for agent_name, result in agent_results.items():
        w      = weights.get(agent_name, 0.1)
        signal = result.get("signal", "NEUTRAL")
        conf   = float(result.get("confidence", 0.5))

        if signal == "BUY":
            buy_score  += w * conf
        elif signal == "SELL":
            sell_score += w * conf
        # NEUTRAL contributes 0 to either

    buy_score  = round(buy_score,  4)
    sell_score = round(sell_score, 4)

    # Decision: must beat threshold AND beat opposing score
    if buy_score >= CONFIDENCE_THRESHOLD and buy_score > sell_score:
        decision = "EXECUTE"
    elif sell_score >= CONFIDENCE_THRESHOLD and sell_score > buy_score:
        decision = "EXECUTE_SELL"   # Future: enable short selling
    else:
        decision = "HOLD"

    print(f"{Fore.CYAN}[Consensus] Buy={buy_score:.3f} | Sell={sell_score:.3f} | Threshold={CONFIDENCE_THRESHOLD} → {decision}{Style.RESET_ALL}")

    return {
        "decision":         decision,
        "buy_score":        buy_score,
        "sell_score":       sell_score,
        "threshold":        CONFIDENCE_THRESHOLD,
        "weights_used":     weights,
        "veto_active":      False,
        "veto_reason":      None,
        "individual_votes": _summarize_votes(agent_results),
    }


def _summarize_votes(agent_results: dict) -> dict:
    return {
        name: {
            "signal":     r.get("signal", "N/A"),
            "confidence": round(float(r.get("confidence", 0)), 3),
            "reasoning":  r.get("reasoning", ""),
        }
        for name, r in agent_results.items()
    }

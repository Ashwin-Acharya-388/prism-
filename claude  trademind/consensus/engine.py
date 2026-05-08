"""
consensus/engine.py
Weighted voting consensus — OpenClaw compatible.
Reads/writes adaptive_weights.yaml so weights are fully
inspectable as plain text without running any code.
"""

import yaml
from datetime import datetime
from pathlib import Path
from config.settings import CONFIDENCE_THRESHOLD

WEIGHTS_FILE = Path(__file__).parent.parent / "memory" / "adaptive_weights.yaml"

_DEFAULT = {
    "fundamental": 0.20,
    "technical":   0.20,
    "sentiment":   0.25,
    "risk":        0.25,
    "execution":   0.10,
}


def _load_weights() -> dict:
    if WEIGHTS_FILE.exists():
        try:
            data = yaml.safe_load(WEIGHTS_FILE.read_text())
            w = data.get("weights", {})
            if set(w.keys()) == set(_DEFAULT.keys()):
                return dict(w)
        except Exception:
            pass
    return dict(_DEFAULT)


def _save_weights(weights: dict, history_entry: dict = None):
    WEIGHTS_FILE.parent.mkdir(exist_ok=True)
    existing = {}
    if WEIGHTS_FILE.exists():
        try:
            existing = yaml.safe_load(WEIGHTS_FILE.read_text()) or {}
        except Exception:
            pass
    existing["weights"] = weights
    existing.setdefault("metadata", {})
    existing["metadata"]["last_updated"] = datetime.now().isoformat()
    existing["metadata"].setdefault("total_decisions", 0)
    existing["metadata"]["total_decisions"] += 1
    if history_entry:
        existing.setdefault("history", [])
        existing["history"].append(history_entry)
    WEIGHTS_FILE.write_text(yaml.dump(existing, default_flow_style=False))


def _normalize(weights: dict) -> dict:
    total = sum(weights.values())
    return {k: round(v / total, 4) for k, v in weights.items()}


def update_weights(agent_name: str, was_correct: bool):
    weights = _load_weights()
    lr = 0.02
    old = weights.get(agent_name, 0.20)
    weights[agent_name] = min(old + lr, 0.50) if was_correct else max(old - lr, 0.05)
    weights = _normalize(weights)
    _save_weights(weights, {
        "timestamp": datetime.now().isoformat(),
        "agent": agent_name,
        "was_correct": was_correct,
        "old_weight": round(old, 4),
        "new_weight": weights[agent_name],
    })
    return weights


def run(agent_results: dict) -> dict:
    weights = _normalize(_load_weights())

    risk = agent_results.get("risk", {})
    if risk.get("veto"):
        return {
            "decision": "HOLD", "buy_score": 0.0, "sell_score": 0.0,
            "threshold": CONFIDENCE_THRESHOLD, "weights_used": weights,
            "veto_active": True, "veto_reason": risk.get("veto_reason"),
            "individual_votes": _summarize(agent_results),
        }

    execution = agent_results.get("execution", {})
    if not execution.get("can_execute", True):
        return {
            "decision": "HOLD", "buy_score": 0.0, "sell_score": 0.0,
            "threshold": CONFIDENCE_THRESHOLD, "weights_used": weights,
            "veto_active": False, "veto_reason": execution.get("reasoning"),
            "individual_votes": _summarize(agent_results),
        }

    buy_score = sell_score = 0.0
    for name, result in agent_results.items():
        w = weights.get(name, 0.10)
        signal = result.get("signal", "NEUTRAL")
        conf = float(result.get("confidence", 0.5))
        if signal == "BUY":
            buy_score += w * conf
        elif signal == "SELL":
            sell_score += w * conf

    buy_score  = round(buy_score,  4)
    sell_score = round(sell_score, 4)
    decision   = "EXECUTE" if buy_score >= CONFIDENCE_THRESHOLD and buy_score > sell_score else "HOLD"

    return {
        "decision": decision, "buy_score": buy_score, "sell_score": sell_score,
        "threshold": CONFIDENCE_THRESHOLD, "weights_used": weights,
        "veto_active": False, "veto_reason": None,
        "individual_votes": _summarize(agent_results),
    }


def _summarize(agent_results: dict) -> dict:
    return {
        name: {
            "signal": r.get("signal", "N/A"),
            "confidence": round(float(r.get("confidence", 0)), 3),
            "reasoning": r.get("reasoning", ""),
        }
        for name, r in agent_results.items()
    }

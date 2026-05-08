"""
openclaw_bridge.py
══════════════════════════════════════════════════════════════
TradeMind AI — OpenClaw Integration Bridge

This is the single entry point that OpenClaw's TypeScript Skill
Execution Layer calls via subprocess. It accepts CLI arguments,
runs the appropriate Python agent(s), and returns structured JSON
to stdout for OpenClaw to parse.

OpenClaw skill files call this like:
  python openclaw_bridge.py --ticker AAPL --amount 5000 --mode full
  python openclaw_bridge.py --ticker TSLA --amount 2000 --mode fundamental
  python openclaw_bridge.py --update-weights --agent sentiment --correct true

All output is JSON to stdout. Logs go to stderr.
══════════════════════════════════════════════════════════════
"""

import sys
import json
import argparse
import traceback
from datetime import datetime
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))


def _emit(data: dict):
    """Write JSON result to stdout for OpenClaw to consume."""
    print(json.dumps(data, indent=2, default=str))


def _err(msg: str):
    """Write error message to stderr (not consumed by OpenClaw parser)."""
    print(f"[bridge:error] {msg}", file=sys.stderr)


def run_fundamental(ticker: str, amount: float) -> dict:
    from agents.fundamental_agent import run
    return run(ticker)


def run_technical(ticker: str, amount: float) -> dict:
    from agents.technical_agent import run
    return run(ticker)


def run_sentiment(ticker: str, amount: float) -> dict:
    from agents.sentiment_agent import run
    return run(ticker)


def run_risk(ticker: str, amount: float, portfolio_value: float) -> dict:
    from agents.risk_agent import run
    return run(ticker, amount, portfolio_value)


def run_execution(ticker: str, amount: float, decision: str) -> dict:
    from agents.execution_agent import run
    return run(ticker, amount, decision)


def run_full_pipeline(ticker: str, amount: float, portfolio_value: float) -> dict:
    """
    Run all 5 agents + consensus + execution + memory + audit.
    This is the main mode called by the consensus.skill.md.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from consensus.engine import run as consensus_run
    from memory.store import save_decision
    from logs.audit import log as audit_log

    ticker = ticker.upper()
    results = {}

    print(f"[bridge] Starting full pipeline: {ticker} ${amount:,.0f}", file=sys.stderr)

    # Run fundamental, technical, sentiment in parallel
    with ThreadPoolExecutor(max_workers=3) as ex:
        futures = {
            ex.submit(run_fundamental, ticker, amount): "fundamental",
            ex.submit(run_technical,   ticker, amount): "technical",
            ex.submit(run_sentiment,   ticker, amount): "sentiment",
        }
        for future in as_completed(futures):
            name = futures[future]
            try:
                results[name] = future.result()
            except Exception as e:
                _err(f"Agent {name} failed: {e}")
                results[name] = {
                    "signal": "NEUTRAL", "confidence": 0.3,
                    "reasoning": f"Agent failed: {str(e)}"
                }

    # Risk and execution always sequential
    try:
        results["risk"] = run_risk(ticker, amount, portfolio_value)
    except Exception as e:
        _err(f"Risk agent failed: {e}")
        results["risk"] = {
            "signal": "NEUTRAL", "confidence": 0.3, "veto": False,
            "veto_reason": None, "recommended_size": amount * 0.5,
            "reasoning": f"Risk agent failed: {str(e)}", "metrics": {}
        }

    # Pre-execution check (readiness only)
    try:
        results["execution"] = run_execution(ticker, amount, "HOLD")
    except Exception as e:
        results["execution"] = {
            "signal": "NEUTRAL", "confidence": 0.7, "can_execute": True,
            "reasoning": f"Execution check failed: {str(e)}"
        }

    # Consensus
    consensus = consensus_run(results)

    # Final execution if threshold met
    final_exec = {"order_id": None, "simulated": True,
                  "reasoning": "No trade executed — below threshold"}

    if consensus["decision"] == "EXECUTE":
        rec_size = results["risk"].get("recommended_size", amount)
        try:
            final_exec = run_execution(ticker, rec_size, "EXECUTE")
        except Exception as e:
            _err(f"Execution failed: {e}")
            final_exec["reasoning"] = f"Execution error: {str(e)}"

    # Persist to memory and audit
    decision_data = {
        "agent_results":   results,
        "consensus":       consensus,
        "execution":       final_exec,
        "amount":          amount,
        "portfolio_value": portfolio_value,
    }
    try:
        save_decision(ticker, decision_data)
        audit_log(ticker, amount, results, consensus, final_exec)
    except Exception as e:
        _err(f"Memory/audit write failed: {e}")

    return {
        "ticker":       ticker,
        "amount":       amount,
        "timestamp":    datetime.now().isoformat(),
        "agents":       {
            name: {
                "signal":     r.get("signal"),
                "confidence": round(float(r.get("confidence", 0)), 3),
                "reasoning":  r.get("reasoning", ""),
            }
            for name, r in results.items()
        },
        "consensus":    consensus,
        "execution":    final_exec,
        "decision":     consensus["decision"],
        "buy_score":    consensus["buy_score"],
        "sell_score":   consensus["sell_score"],
        "threshold":    consensus["threshold"],
        "veto_active":  consensus["veto_active"],
        "veto_reason":  consensus.get("veto_reason"),
    }


def run_heartbeat_scan() -> dict:
    """
    Called by OpenClaw HEARTBEAT daemon every morning.
    Scans all tickers in memory/watchlist.yaml.
    """
    import yaml

    watchlist_path = Path(__file__).parent / "memory" / "watchlist.yaml"
    if not watchlist_path.exists():
        return {"error": "watchlist.yaml not found"}

    with open(watchlist_path) as f:
        config = yaml.safe_load(f)

    portfolio_value = config.get("settings", {}).get("portfolio_value", 100_000)
    tickers = [
        t for t in config.get("watchlist", [])
        if t.get("enabled", True)
    ]

    results = []
    alerts  = []

    print(f"\n{'═'*45}", file=sys.stderr)
    print(f"  TradeMind Morning Scan — {datetime.now().strftime('%Y-%m-%d')}", file=sys.stderr)
    print(f"{'═'*45}", file=sys.stderr)

    for item in tickers:
        ticker = item["ticker"]
        amount = item.get("default_amount", 1000)
        try:
            result = run_full_pipeline(ticker, amount, portfolio_value)
            decision = result["decision"]
            buy_score = result["buy_score"]

            results.append({
                "ticker":    ticker,
                "decision":  decision,
                "buy_score": buy_score,
                "threshold": result["threshold"],
            })

            status = "🚨 EXECUTE" if decision == "EXECUTE" else "  HOLD   "
            print(f"  {ticker:6s} → {status} (buy={buy_score:.3f}, threshold={result['threshold']})", file=sys.stderr)

            if decision == "EXECUTE":
                alerts.append({
                    "ticker":    ticker,
                    "buy_score": buy_score,
                    "timestamp": datetime.now().isoformat(),
                })

        except Exception as e:
            _err(f"Scan failed for {ticker}: {e}")
            results.append({"ticker": ticker, "decision": "ERROR", "error": str(e)})

    print(f"{'═'*45}", file=sys.stderr)
    if alerts:
        for a in alerts:
            print(f"\n🚨 TRADEMIND ALERT: {a['ticker']} hit EXECUTE threshold "
                  f"(buy_score={a['buy_score']:.3f})", file=sys.stderr)
    else:
        print("  No EXECUTE signals today.", file=sys.stderr)

    # Save alerts to memory
    if alerts:
        alerts_path = Path(__file__).parent / "memory" / "alerts.yaml"
        existing = []
        if alerts_path.exists():
            import yaml
            with open(alerts_path) as f:
                existing = yaml.safe_load(f) or []
        existing.extend(alerts)
        import yaml
        with open(alerts_path, "w") as f:
            yaml.dump(existing, f, default_flow_style=False)

    return {"scan_date": datetime.now().date().isoformat(), "results": results, "alerts": alerts}


def update_weights(agent_name: str, was_correct: bool):
    """Update adaptive weights after a trade outcome is known."""
    from consensus.engine import update_weights as _update
    _update(agent_name, was_correct)
    return {"status": "updated", "agent": agent_name, "was_correct": was_correct}


def main():
    parser = argparse.ArgumentParser(
        description="TradeMind AI — OpenClaw Bridge",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python openclaw_bridge.py --ticker AAPL --amount 5000 --mode full
  python openclaw_bridge.py --ticker TSLA --amount 2000 --mode fundamental
  python openclaw_bridge.py --ticker NVDA --amount 3000 --mode technical
  python openclaw_bridge.py --ticker SPY  --amount 1000 --mode sentiment
  python openclaw_bridge.py --ticker AAPL --amount 5000 --mode risk
  python openclaw_bridge.py --mode heartbeat
  python openclaw_bridge.py --update-weights --agent sentiment --correct true
        """
    )

    # Main arguments
    parser.add_argument("--ticker",    type=str,   help="Stock ticker symbol (e.g. AAPL)")
    parser.add_argument("--amount",    type=float, default=1000, help="Trade amount in USD")
    parser.add_argument("--portfolio", type=float, default=100_000, help="Portfolio value in USD")
    parser.add_argument("--mode",      type=str,   default="full",
                        choices=["full", "fundamental", "technical", "sentiment", "risk", "execution", "heartbeat"],
                        help="Which agent(s) to run")
    parser.add_argument("--decision",  type=str,   default="HOLD",
                        help="For execution mode: EXECUTE or HOLD")

    # Weight update arguments
    parser.add_argument("--update-weights", action="store_true", help="Update adaptive weights")
    parser.add_argument("--agent",   type=str, help="Agent name for weight update")
    parser.add_argument("--correct", type=str, help="Was agent correct? true/false")

    args = parser.parse_args()

    try:
        # Weight update mode
        if args.update_weights:
            if not args.agent or args.correct is None:
                _emit({"error": "--agent and --correct required for weight update"})
                sys.exit(1)
            was_correct = args.correct.lower() == "true"
            result = update_weights(args.agent, was_correct)
            _emit(result)
            return

        # Heartbeat mode — no ticker needed
        if args.mode == "heartbeat":
            result = run_heartbeat_scan()
            _emit(result)
            return

        # All other modes require ticker
        if not args.ticker:
            _emit({"error": "--ticker required for mode: " + args.mode})
            sys.exit(1)

        ticker = args.ticker.upper()

        if args.mode == "full":
            result = run_full_pipeline(ticker, args.amount, args.portfolio)

        elif args.mode == "fundamental":
            result = run_fundamental(ticker, args.amount)

        elif args.mode == "technical":
            result = run_technical(ticker, args.amount)

        elif args.mode == "sentiment":
            result = run_sentiment(ticker, args.amount)

        elif args.mode == "risk":
            result = run_risk(ticker, args.amount, args.portfolio)

        elif args.mode == "execution":
            result = run_execution(ticker, args.amount, args.decision)

        _emit(result)

    except KeyboardInterrupt:
        _emit({"error": "interrupted"})
        sys.exit(1)

    except Exception as e:
        _err(traceback.format_exc())
        _emit({
            "error":     str(e),
            "traceback": traceback.format_exc(),
            "timestamp": datetime.now().isoformat(),
        })
        sys.exit(1)


if __name__ == "__main__":
    main()

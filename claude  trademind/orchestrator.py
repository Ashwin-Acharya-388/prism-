"""
orchestrator.py
TradeMind AI — Main orchestration engine.
Coordinates all five agents → consensus → execution → audit.
"""

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from colorama import Fore, Style, init as colorama_init

from agents import fundamental_agent, technical_agent, sentiment_agent, risk_agent, execution_agent
from consensus import engine as consensus_engine
from memory import store as memory_store
from logs import audit
from agents.ollama_client import check_ollama_health

colorama_init(autoreset=True)


def _run_agent_safely(name: str, fn, *args) -> tuple[str, dict]:
    """Run an agent function and catch any exceptions."""
    try:
        return name, fn(*args)
    except Exception as e:
        print(f"{Fore.RED}[Orchestrator] Agent '{name}' failed: {e}{Style.RESET_ALL}")
        return name, {
            "signal": "NEUTRAL",
            "confidence": 0.3,
            "reasoning": f"Agent failed: {str(e)}",
        }


def analyze(ticker: str, amount: float, portfolio_value: float = 100_000,
            parallel: bool = True) -> dict:
    """
    Full TradeMind analysis pipeline.

    Args:
        ticker:          Stock ticker (e.g., "AAPL")
        amount:          Dollar amount to trade
        portfolio_value: Total portfolio size for position sizing
        parallel:        Run agents concurrently for speed

    Returns:
        Full decision dict with all agent results, consensus, and execution outcome.
    """
    ticker = ticker.upper().strip()

    print(f"\n{'═'*60}")
    print(f"  {Fore.CYAN}TradeMind AI — Analyzing {ticker} | ${amount:,.0f}{Style.RESET_ALL}")
    print(f"{'═'*60}\n")

    # ── Step 1: Check Ollama ──────────────────────────────
    if not check_ollama_health():
        print(f"{Fore.RED}Ollama is not running or model not found.{Style.RESET_ALL}")
        print(f"  → Start Ollama: {Fore.YELLOW}ollama serve{Style.RESET_ALL}")
        print(f"  → Pull model:   {Fore.YELLOW}ollama pull phi3:mini{Style.RESET_ALL}")
        return {"error": "Ollama not available"}

    # ── Step 2: Check memory for past decisions ───────────
    history = memory_store.load_recent(ticker, limit=3)
    if history:
        print(f"{Fore.CYAN}[Memory] Found {len(history)} past decisions for {ticker}{Style.RESET_ALL}")

    # ── Step 3: Run agents ────────────────────────────────
    t_start = time.time()
    agent_results = {}

    if parallel:
        # Run fundamental, technical, sentiment in parallel (independent)
        # Risk runs after we have their results (needs ticker only)
        # Execution runs last
        with ThreadPoolExecutor(max_workers=3) as ex:
            futures = {
                ex.submit(_run_agent_safely, "fundamental", fundamental_agent.run, ticker): "fundamental",
                ex.submit(_run_agent_safely, "technical",   technical_agent.run,   ticker): "technical",
                ex.submit(_run_agent_safely, "sentiment",   sentiment_agent.run,   ticker): "sentiment",
            }
            for future in as_completed(futures):
                name, result = future.result()
                agent_results[name] = result
    else:
        # Sequential mode for debugging
        for name, fn, args in [
            ("fundamental", fundamental_agent.run, (ticker,)),
            ("technical",   technical_agent.run,   (ticker,)),
            ("sentiment",   sentiment_agent.run,   (ticker,)),
        ]:
            _, result = _run_agent_safely(name, fn, *args)
            agent_results[name] = result

    # Risk and execution always run sequentially (depend on amount)
    _, risk_result = _run_agent_safely("risk", risk_agent.run, ticker, amount, portfolio_value)
    agent_results["risk"] = risk_result

    # Pre-consensus execution check (readiness only, not trade yet)
    _, exec_result = _run_agent_safely("execution", execution_agent.run, ticker, amount, "HOLD")
    agent_results["execution"] = exec_result

    t_agents = time.time() - t_start
    print(f"\n{Fore.CYAN}[Orchestrator] All agents completed in {t_agents:.1f}s{Style.RESET_ALL}")

    # ── Step 4: Consensus ─────────────────────────────────
    print(f"\n{Fore.CYAN}[Orchestrator] Computing consensus...{Style.RESET_ALL}")
    consensus = consensus_engine.run(agent_results)

    # ── Step 5: Execute (if threshold met) ────────────────
    final_exec = {"order_id": None, "simulated": True, "reasoning": "No trade executed"}

    if consensus["decision"] == "EXECUTE":
        rec_size = agent_results["risk"].get("recommended_size", amount)
        print(f"\n{Fore.GREEN}[Orchestrator] THRESHOLD MET → Executing ${rec_size:,.0f} order{Style.RESET_ALL}")
        _, final_exec = _run_agent_safely("execution_final", execution_agent.run, ticker, rec_size, "EXECUTE")
    else:
        reason = consensus.get("veto_reason") or f"Buy score {consensus['buy_score']:.3f} < threshold {consensus['threshold']}"
        print(f"\n{Fore.YELLOW}[Orchestrator] HOLD — {reason}{Style.RESET_ALL}")

    # ── Step 6: Audit + Memory ────────────────────────────
    decision_data = {
        "agent_results": agent_results,
        "consensus":     consensus,
        "execution":     final_exec,
        "amount":        amount,
        "portfolio_value": portfolio_value,
    }

    audit.log(ticker, amount, agent_results, consensus, final_exec)
    memory_store.save_decision(ticker, decision_data)

    total_time = time.time() - t_start

    # ── Step 7: Print summary ─────────────────────────────
    _print_summary(ticker, amount, agent_results, consensus, final_exec, total_time)

    return decision_data


def _print_summary(ticker, amount, agent_results, consensus, exec_result, elapsed):
    """Print a clean terminal summary of the decision."""
    from tabulate import tabulate

    print(f"\n{'═'*60}")
    print(f"  {Fore.CYAN}DECISION SUMMARY — {ticker}{Style.RESET_ALL}")
    print(f"{'═'*60}")

    # Agent table
    rows = []
    for name, r in agent_results.items():
        sig   = r.get("signal", "?")
        color = Fore.GREEN if sig == "BUY" else (Fore.RED if sig == "SELL" else Fore.WHITE)
        rows.append([
            name.capitalize(),
            f"{color}{sig}{Style.RESET_ALL}",
            f"{r.get('confidence', 0):.2f}",
            r.get("reasoning", "")[:55],
        ])

    print(tabulate(rows, headers=["Agent", "Signal", "Conf", "Reasoning"], tablefmt="simple"))

    # Consensus block
    print(f"\n  Buy Score:  {consensus['buy_score']:.4f}")
    print(f"  Sell Score: {consensus['sell_score']:.4f}")
    print(f"  Threshold:  {consensus['threshold']}")

    if consensus["veto_active"]:
        print(f"\n  {Fore.RED}⛔ VETO: {consensus['veto_reason']}{Style.RESET_ALL}")

    dec = consensus["decision"]
    dec_color = Fore.GREEN if dec == "EXECUTE" else Fore.YELLOW
    print(f"\n  Final Decision: {dec_color}{dec}{Style.RESET_ALL}")

    if exec_result.get("order_id"):
        sim = " [SIMULATED]" if exec_result.get("simulated") else " [LIVE PAPER]"
        print(f"  Order ID: {exec_result['order_id']}{sim}")

    print(f"\n  Total time: {elapsed:.1f}s")
    print(f"{'═'*60}\n")

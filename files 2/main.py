"""
main.py
TradeMind AI — Interactive CLI
Usage:
    python main.py                  # Interactive mode
    python main.py AAPL 5000        # Direct analysis
    python main.py --audit          # Show recent audit log
    python main.py --health         # Check system health
"""

import sys
import argparse
from colorama import Fore, Style, init as colorama_init

colorama_init(autoreset=True)

BANNER = f"""
{Fore.CYAN}
 ████████╗██████╗  █████╗ ██████╗ ███████╗███╗   ███╗██╗███╗   ██╗██████╗ 
 ╚══██╔══╝██╔══██╗██╔══██╗██╔══██╗██╔════╝████╗ ████║██║████╗  ██║██╔══██╗
    ██║   ██████╔╝███████║██║  ██║█████╗  ██╔████╔██║██║██╔██╗ ██║██║  ██║
    ██║   ██╔══██╗██╔══██║██║  ██║██╔══╝  ██║╚██╔╝██║██║██║╚██╗██║██║  ██║
    ██║   ██║  ██║██║  ██║██████╔╝███████╗██║ ╚═╝ ██║██║██║ ╚████║██████╔╝
    ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝ ╚══════╝╚═╝     ╚═╝╚═╝╚═╝  ╚═══╝╚═════╝ 
{Style.RESET_ALL}
  {Fore.WHITE}Multi-Agent Financial Decision System{Style.RESET_ALL}
  {Fore.YELLOW}⚠  Paper trading only — No real money{Style.RESET_ALL}
  {Fore.CYAN}  Model: phi3:mini via Ollama{Style.RESET_ALL}
"""


def run_health_check():
    """Check all system dependencies."""
    from agents.ollama_client import check_ollama_health
    from config.settings import ALPACA_API_KEY, NEWS_API_KEY, CONFIDENCE_THRESHOLD

    print(f"\n{Fore.CYAN}── System Health Check ──{Style.RESET_ALL}\n")

    # Ollama
    ollama_ok = check_ollama_health()
    status = f"{Fore.GREEN}✓ Running{Style.RESET_ALL}" if ollama_ok else f"{Fore.RED}✗ Not available{Style.RESET_ALL}"
    print(f"  Ollama:      {status}")

    # Alpaca
    alpaca_ok = ALPACA_API_KEY and ALPACA_API_KEY != "your_alpaca_key_here"
    status = f"{Fore.GREEN}✓ Configured{Style.RESET_ALL}" if alpaca_ok else f"{Fore.YELLOW}⚠ Not set (simulation mode){Style.RESET_ALL}"
    print(f"  Alpaca API:  {status}")

    # NewsAPI
    news_ok = NEWS_API_KEY and NEWS_API_KEY != "your_newsapi_key_here"
    status = f"{Fore.GREEN}✓ Configured{Style.RESET_ALL}" if news_ok else f"{Fore.YELLOW}⚠ Not set (Yahoo Finance fallback){Style.RESET_ALL}"
    print(f"  NewsAPI:     {status}")

    # Python packages
    packages = {
        "yfinance":    "yfinance",
        "pandas":      "pandas",
        "pandas-ta":   "pandas_ta",
        "transformers":"transformers",
        "tabulate":    "tabulate",
    }
    print(f"\n  {Fore.CYAN}── Python Packages ──{Style.RESET_ALL}")
    for display, pkg in packages.items():
        try:
            __import__(pkg)
            print(f"  {display:14s} {Fore.GREEN}✓{Style.RESET_ALL}")
        except ImportError:
            print(f"  {display:14s} {Fore.RED}✗ missing{Style.RESET_ALL}")

    print(f"\n  Confidence threshold: {CONFIDENCE_THRESHOLD}")
    print()


def run_audit():
    """Show recent audit records."""
    from logs.audit import print_latest
    print(f"\n{Fore.CYAN}── Recent Decisions ──{Style.RESET_ALL}")
    print_latest(n=5)
    print()


def run_analysis(ticker: str, amount: float):
    """Run the full analysis pipeline."""
    from orchestrator import analyze
    result = analyze(ticker, amount)
    if "error" in result:
        print(f"\n{Fore.RED}Analysis failed: {result['error']}{Style.RESET_ALL}")
        sys.exit(1)


def interactive_mode():
    """Interactive prompt loop."""
    print(BANNER)
    print(f"  {Fore.WHITE}Commands:{Style.RESET_ALL}")
    print(f"    {Fore.CYAN}<TICKER> <AMOUNT>{Style.RESET_ALL}  — Analyze a stock (e.g., AAPL 5000)")
    print(f"    {Fore.CYAN}audit{Style.RESET_ALL}              — Show recent decisions")
    print(f"    {Fore.CYAN}health{Style.RESET_ALL}             — Check system health")
    print(f"    {Fore.CYAN}quit{Style.RESET_ALL}               — Exit\n")

    while True:
        try:
            raw = input(f"{Fore.CYAN}TradeMind>{Style.RESET_ALL} ").strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{Fore.YELLOW}Goodbye.{Style.RESET_ALL}")
            break

        if not raw:
            continue

        parts = raw.lower().split()
        cmd   = parts[0]

        if cmd in ("quit", "exit", "q"):
            print(f"{Fore.YELLOW}Goodbye.{Style.RESET_ALL}")
            break

        elif cmd == "health":
            run_health_check()

        elif cmd == "audit":
            run_audit()

        elif len(parts) >= 2:
            ticker = parts[0].upper()
            try:
                amount = float(parts[1].replace(",", "").replace("$", ""))
                run_analysis(ticker, amount)
            except ValueError:
                print(f"{Fore.RED}Invalid amount: {parts[1]}{Style.RESET_ALL}")

        elif len(parts) == 1 and parts[0] not in ("health", "audit"):
            print(f"{Fore.YELLOW}Usage: <TICKER> <AMOUNT>  e.g., AAPL 5000{Style.RESET_ALL}")

        else:
            print(f"{Fore.RED}Unknown command. Type 'quit' to exit.{Style.RESET_ALL}")


def main():
    parser = argparse.ArgumentParser(description="TradeMind AI — Multi-Agent Trading System")
    parser.add_argument("ticker",  nargs="?", help="Stock ticker (e.g., AAPL)")
    parser.add_argument("amount",  nargs="?", type=float, help="Trade amount in USD")
    parser.add_argument("--audit",  action="store_true", help="Show audit log")
    parser.add_argument("--health", action="store_true", help="Check system health")

    args = parser.parse_args()

    if args.health:
        run_health_check()
    elif args.audit:
        run_audit()
    elif args.ticker and args.amount:
        print(BANNER)
        run_analysis(args.ticker, args.amount)
    else:
        interactive_mode()


if __name__ == "__main__":
    main()

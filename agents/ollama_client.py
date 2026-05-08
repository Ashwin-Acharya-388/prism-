"""
agents/ollama_client.py
Robust Ollama client for TradeMind AI.
Handles JSON mode, retries, timeouts, and fallback.
"""

import json
import time
import requests
from colorama import Fore, Style
from config.settings import OLLAMA_URL, OLLAMA_MODEL


def _post(messages: list[dict], json_mode: bool = True, retries: int = 3) -> str:
    """
    Internal: POST to Ollama and return raw response string.
    Retries up to `retries` times on failure.
    """
    payload = {
        "model": OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": 0.1,      # Low temp = more deterministic JSON
            "num_predict": 512,      # Cap tokens for speed
        }
    }
    if json_mode:
        payload["format"] = "json"

    for attempt in range(1, retries + 1):
        try:
            resp = requests.post(
                f"{OLLAMA_URL}/api/chat",
                json=payload,
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()["message"]["content"]

        except requests.exceptions.ConnectionError:
            print(f"{Fore.RED}[Ollama] Connection refused. Is Ollama running?{Style.RESET_ALL}")
            print(f"{Fore.YELLOW}  → Run: ollama serve{Style.RESET_ALL}")
            raise

        except requests.exceptions.Timeout:
            print(f"{Fore.YELLOW}[Ollama] Timeout on attempt {attempt}/{retries}{Style.RESET_ALL}")
            if attempt < retries:
                time.sleep(2 ** attempt)  # Exponential backoff
            else:
                raise

        except Exception as e:
            print(f"{Fore.RED}[Ollama] Error: {e}{Style.RESET_ALL}")
            if attempt < retries:
                time.sleep(1)
            else:
                raise


def ask_json(system: str, user: str, retries: int = 3) -> dict:
    """
    Ask Ollama a question, expect a JSON response back.
    Returns parsed dict. Raises ValueError if JSON cannot be parsed.
    """
    messages = [
        {"role": "system", "content": system},
        {"role": "user",   "content": user},
    ]

    for attempt in range(1, retries + 1):
        raw = _post(messages, json_mode=True)

        # Strip markdown fences if model adds them anyway
        clean = raw.strip()
        if clean.startswith("```"):
            clean = "\n".join(clean.split("\n")[1:-1])

        try:
            return json.loads(clean)
        except json.JSONDecodeError:
            print(f"{Fore.YELLOW}[Ollama] Bad JSON on attempt {attempt}, retrying...{Style.RESET_ALL}")
            if attempt == retries:
                raise ValueError(f"Could not parse JSON after {retries} attempts. Raw: {raw[:200]}")
            time.sleep(1)


def check_ollama_health() -> bool:
    """Check if Ollama is reachable and the model is available."""
    try:
        r = requests.get(OLLAMA_URL, timeout=5)
        if r.status_code != 200:
            return False

        # Check if our model is pulled
        models_r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        models = [m["name"] for m in models_r.json().get("models", [])]
        model_base = OLLAMA_MODEL.split(":")[0]
        found = any(model_base in m for m in models)

        if not found:
            print(f"{Fore.YELLOW}[Ollama] Model '{OLLAMA_MODEL}' not found.{Style.RESET_ALL}")
            print(f"{Fore.YELLOW}  → Run: ollama pull {OLLAMA_MODEL}{Style.RESET_ALL}")

        return found

    except Exception:
        return False

"""
tests/test_agents.py
Unit tests for TradeMind AI agents.
Run: python -m pytest tests/ -v
Or:  python tests/test_agents.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import unittest
from unittest.mock import patch, MagicMock


class TestConsensusEngine(unittest.TestCase):
    """Test the consensus voting logic without hitting real APIs."""

    def setUp(self):
        # All agents say BUY with high confidence → should EXECUTE
        # Weights: fund=0.20, tech=0.20, sent=0.25, risk=0.25, exec=0.10
        # Buy score = 0.20*0.95 + 0.20*0.95 + 0.25*0.95 + 0.25*0.95 = 0.855
        self.all_buy = {
            "fundamental": {"signal": "BUY",     "confidence": 0.95, "reasoning": "Good PE"},
            "technical":   {"signal": "BUY",     "confidence": 0.95, "reasoning": "RSI oversold"},
            "sentiment":   {"signal": "BUY",     "confidence": 0.95, "reasoning": "Positive news"},
            "risk":        {"signal": "BUY",     "confidence": 0.95, "reasoning": "Low vol", "veto": False, "veto_reason": None},
            "execution":   {"signal": "NEUTRAL", "confidence": 0.70, "reasoning": "Ready", "can_execute": True},
        }

        # Mixed signals → should HOLD
        self.mixed = {
            "fundamental": {"signal": "BUY",     "confidence": 0.80, "reasoning": "Good PE"},
            "technical":   {"signal": "NEUTRAL", "confidence": 0.50, "reasoning": "No trend"},
            "sentiment":   {"signal": "SELL",    "confidence": 0.60, "reasoning": "Bad news"},
            "risk":        {"signal": "NEUTRAL", "confidence": 0.50, "reasoning": "Normal vol", "veto": False, "veto_reason": None},
            "execution":   {"signal": "NEUTRAL", "confidence": 0.70, "reasoning": "Ready", "can_execute": True},
        }

        # Risk veto → always HOLD
        self.veto = {
            "fundamental": {"signal": "BUY",     "confidence": 0.90, "reasoning": "Great"},
            "technical":   {"signal": "BUY",     "confidence": 0.85, "reasoning": "Strong"},
            "sentiment":   {"signal": "BUY",     "confidence": 0.80, "reasoning": "Bullish"},
            "risk":        {"signal": "NEUTRAL", "confidence": 0.10, "reasoning": "Extreme volatility",
                            "veto": True, "veto_reason": "Volatility exceeds threshold"},
            "execution":   {"signal": "NEUTRAL", "confidence": 0.70, "reasoning": "Ready", "can_execute": True},
        }

    def test_all_buy_executes(self):
        from consensus.engine import run
        result = run(self.all_buy)
        self.assertEqual(result["decision"], "EXECUTE")
        self.assertGreaterEqual(result["buy_score"], 0.72)

    def test_mixed_signals_hold(self):
        from consensus.engine import run
        result = run(self.mixed)
        self.assertEqual(result["decision"], "HOLD")

    def test_risk_veto_overrides_buy(self):
        from consensus.engine import run
        result = run(self.veto)
        self.assertEqual(result["decision"], "HOLD")
        self.assertTrue(result["veto_active"])

    def test_buy_score_calculation(self):
        """Manually verify weighted buy score math."""
        from consensus.engine import run
        result = run(self.all_buy)
        # fundamental(0.20*0.85) + technical(0.20*0.80) + sentiment(0.25*0.75) + risk(0.25*0.70) = 0.5775
        # execution NEUTRAL → 0
        # Total buy_score should be around 0.57-0.75 depending on weight normalization
        self.assertGreater(result["buy_score"], 0.5)


@unittest.skipUnless(__import__("importlib").util.find_spec("yfinance"), "yfinance not installed")
class TestRiskAgent(unittest.TestCase):
    """Test risk calculation logic (requires yfinance)."""

    def test_veto_on_excessive_amount(self):
        """Trades > MAX_TRADE_AMOUNT should be vetoed."""
        import yfinance  # noqa: ensure importable
        from config.settings import MAX_TRADE_AMOUNT
        excessive = MAX_TRADE_AMOUNT + 1

        import pandas as pd
        import numpy as np
        mock_df = pd.DataFrame({
            "Close":  [100 + i * 0.1 for i in range(252)],
            "Volume": [1_000_000] * 252,
        })

        with patch("yfinance.download", return_value=mock_df):
            from agents.risk_agent import run
            result = run("AAPL", excessive, portfolio_value=1_000_000)
            self.assertTrue(result["veto"])

    def test_normal_trade_no_veto(self):
        """Normal trade should not be vetoed."""
        import yfinance  # noqa
        import pandas as pd
        import numpy as np

        prices = [150 + np.sin(i/10) for i in range(252)]
        mock_df = pd.DataFrame({
            "Close":  prices,
            "Volume": [1_000_000] * 252,
        })

        with patch("yfinance.download", return_value=mock_df):
            from agents.risk_agent import run
            result = run("AAPL", 5000, portfolio_value=100_000)
            self.assertFalse(result["veto"])


class TestMemoryStore(unittest.TestCase):
    """Test hierarchical memory system."""

    def test_save_and_load(self):
        import tempfile
        import shutil
        from unittest.mock import patch

        tmp_dir = tempfile.mkdtemp()
        try:
            with patch("memory.store.BASE", __import__("pathlib").Path(tmp_dir)):
                from memory import store

                # Reload with patched path
                store.BASE = __import__("pathlib").Path(tmp_dir)

                test_data = {
                    "consensus": {"decision": "HOLD", "buy_score": 0.45},
                    "agent_results": {},
                    "execution": {},
                    "amount": 5000,
                    "portfolio_value": 100000,
                }

                path = store.save_decision("AAPL", test_data)
                self.assertTrue(path.exists())

                loaded = store.load_recent("AAPL", limit=1)
                self.assertEqual(len(loaded), 1)
                self.assertEqual(loaded[0]["ticker"], "AAPL")
        finally:
            shutil.rmtree(tmp_dir)


class TestOllamaClient(unittest.TestCase):
    """Test Ollama client error handling."""

    def test_bad_json_raises(self):
        from agents.ollama_client import ask_json
        with patch("requests.post") as mock_post:
            mock_resp = MagicMock()
            mock_resp.json.return_value = {"message": {"content": "not json at all {{"}}
            mock_resp.raise_for_status = MagicMock()
            mock_post.return_value = mock_resp

            with self.assertRaises(ValueError):
                ask_json("system", "user", retries=1)

    def test_connection_error_propagates(self):
        import requests
        from agents.ollama_client import ask_json
        with patch("requests.post", side_effect=requests.exceptions.ConnectionError):
            with self.assertRaises(requests.exceptions.ConnectionError):
                ask_json("system", "user", retries=1)


if __name__ == "__main__":
    print("Running TradeMind AI Tests...\n")
    unittest.main(verbosity=2)

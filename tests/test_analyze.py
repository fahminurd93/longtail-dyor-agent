"""Unit tests for the risk-scoring rules (synthetic inputs, no network)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dyor_agent.analyze import looks_like_mint, score  # noqa: E402


def base_report(**overrides):
    report = {
        "mint": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
        "solana": {"mint_authority": None, "freeze_authority": None,
                   "largest_accounts": [{"pct_of_supply": 3.0}] * 10},
        "coin": {"market_cap_rank": 150, "fdv_usd": 1e8, "volume_24h_usd": 1e7,
                 "change_24h_pct": 2.0, "ath_change_pct": -50.0},
        "onchain": {"total_reserve_usd": 5e6, "fdv_usd": 1e8,
                    "volume_24h_usd": 1e7, "gt_score": 90.0, "pools": []},
        "missing": [], "evidence": [],
    }
    report.update(overrides)
    return report


def test_clean_token_scores_high():
    result = score(base_report())
    assert result["score"] == 100 and result["verdict"] == "LOWER RISK"


def test_live_mint_authority_is_critical():
    report = base_report()
    report["solana"]["mint_authority"] = "SomeAuthority1111111111111111111111111111"
    result = score(report)
    assert result["score"] == 70
    assert result["flags"][0]["severity"] == "critical"


def test_thin_liquidity_and_fdv_ratio_stack():
    report = base_report()
    report["onchain"].update({"total_reserve_usd": 5_000, "fdv_usd": 5_000_000,
                              "volume_24h_usd": 100})
    result = score(report)
    titles = [f["title"] for f in result["flags"]]
    assert "Liquidity under $10k" in titles
    assert "FDV more than 20x liquidity" in titles
    assert result["verdict"] in ("HIGH RISK", "EXTREME RISK")


def test_unlisted_long_tail_flagged():
    result = score(base_report(coin=None, onchain=None))
    assert any("Not listed" in f["title"] for f in result["flags"])


def test_looks_like_mint():
    assert looks_like_mint("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")
    assert not looks_like_mint("BONK")
    assert not looks_like_mint("0x1234567890abcdef1234567890abcdef12345678")

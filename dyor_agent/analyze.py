"""Gather CoinGecko + Solana data for one Solana token and score its risks.

Every figure in the report carries the source it came from; the evidence log
(endpoint, status, timestamp) is attached so a reader can re-run each call.
Missing data (e.g. onchain endpoints without an API key) is reported as
missing, never invented.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .coingecko import CoinGecko, CoinGeckoError
from .solana import Solana, SolanaError

BASE58 = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")


def looks_like_mint(text: str) -> bool:
    return 32 <= len(text) <= 44 and all(c in BASE58 for c in text)


def resolve_mint(cg: CoinGecko, query: str) -> tuple[str, str | None]:
    """Return (mint, coingecko_coin_id|None) for a mint address or ticker/name."""
    query = query.strip()
    if looks_like_mint(query):
        return query, None
    coins = cg.search(query)
    if not coins:
        raise ValueError(f"no CoinGecko coin matches '{query}'")
    # Prefer an exact symbol match, then the best market-cap rank.
    exact = [c for c in coins if c.get("symbol", "").lower() == query.lower()]
    pool = exact or coins
    pool.sort(key=lambda c: c.get("market_cap_rank") or 10**9)
    for candidate in pool[:5]:
        detail = cg.coin(candidate["id"])
        mint = (detail.get("platforms") or {}).get("solana")
        if mint:
            return mint, candidate["id"]
    raise ValueError(f"'{query}' has no Solana contract on CoinGecko; "
                     "paste the mint address instead")


def _f(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def gather(cg: CoinGecko, sol: Solana, mint: str, coin_id: str | None = None) -> dict:
    report: dict = {"mint": mint, "generated_at": datetime.now(timezone.utc).isoformat(),
                    "missing": []}

    # Solana ground truth (authorities, supply, concentration)
    report["solana"] = sol.mint_info(mint)
    supply_ui = None
    if report["solana"]["supply_raw"] and report["solana"]["decimals"] is not None:
        supply_ui = int(report["solana"]["supply_raw"]) / 10 ** report["solana"]["decimals"]
    report["solana"]["supply_ui"] = supply_ui
    try:
        holders = sol.largest_accounts(mint)
        if supply_ui:
            for h in holders:
                h["pct_of_supply"] = (100 * h["ui_amount"] / supply_ui) if h["ui_amount"] else None
        report["solana"]["largest_accounts"] = holders
    except SolanaError as e:
        report["solana"]["largest_accounts"] = []
        report["missing"].append(f"largest holder accounts ({e})")

    # Listed-coin record (works keyless, rate-limited)
    coin = None
    try:
        coin = cg.coin(coin_id) if coin_id else cg.coin_by_contract(mint)
    except CoinGeckoError as e:
        report["missing"].append(f"listed-coin record ({e})")
    if coin:
        md = coin.get("market_data") or {}
        report["coin"] = {
            "id": coin.get("id"), "name": coin.get("name"), "symbol": coin.get("symbol"),
            "market_cap_rank": coin.get("market_cap_rank"),
            "categories": [c for c in (coin.get("categories") or []) if c],
            "price_usd": _f((md.get("current_price") or {}).get("usd")),
            "market_cap_usd": _f((md.get("market_cap") or {}).get("usd")),
            "fdv_usd": _f((md.get("fully_diluted_valuation") or {}).get("usd")),
            "volume_24h_usd": _f((md.get("total_volume") or {}).get("usd")),
            "change_24h_pct": _f(md.get("price_change_percentage_24h")),
            "change_7d_pct": _f(md.get("price_change_percentage_7d")),
            "change_30d_pct": _f(md.get("price_change_percentage_30d")),
            "ath_usd": _f((md.get("ath") or {}).get("usd")),
            "ath_change_pct": _f((md.get("ath_change_percentage") or {}).get("usd")),
            "circulating_supply": _f(md.get("circulating_supply")),
            "total_supply": _f(md.get("total_supply")),
            "homepage": ((coin.get("links") or {}).get("homepage") or [None])[0],
        }
        try:
            chart = cg.market_chart(coin["id"], days=30)
            prices = [p[1] for p in chart.get("prices", []) if p and p[1]]
            if prices:
                report["coin"]["price_history_30d"] = {
                    "points": len(prices), "min": min(prices), "max": max(prices),
                    "first": prices[0], "last": prices[-1],
                    "series": prices[:: max(1, len(prices) // 60)][:60]}
        except CoinGeckoError as e:
            report["missing"].append(f"30d price history ({e})")
    else:
        report["coin"] = None

    # Onchain DEX data (needs API key; Analyst plan during the hackathon)
    report["onchain"] = None
    if cg.has_key:
        try:
            token = cg.onchain_token(mint)["data"]["attributes"]
            pools_raw = cg.onchain_pools(mint).get("data", [])
            pools = []
            for p in pools_raw:
                a = p.get("attributes", {})
                pools.append({
                    "name": a.get("name"), "address": a.get("address"),
                    "dex": ((p.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id"),
                    "reserve_usd": _f(a.get("reserve_in_usd")),
                    "volume_24h_usd": _f((a.get("volume_usd") or {}).get("h24")),
                    "price_change_24h_pct": _f((a.get("price_change_percentage") or {}).get("h24")),
                    "txns_24h": ((a.get("transactions") or {}).get("h24") or {}),
                    "created_at": a.get("pool_created_at"),
                })
            pools.sort(key=lambda p: p["reserve_usd"] or 0, reverse=True)
            info = {}
            try:
                info = cg.onchain_token_info(mint)["data"]["attributes"]
            except CoinGeckoError:
                pass
            report["onchain"] = {
                "name": token.get("name"), "symbol": token.get("symbol"),
                "price_usd": _f(token.get("price_usd")),
                "fdv_usd": _f(token.get("fdv_usd")),
                "market_cap_usd": _f(token.get("market_cap_usd")),
                "total_reserve_usd": _f(token.get("total_reserve_in_usd")),
                "volume_24h_usd": _f((token.get("volume_usd") or {}).get("h24")),
                "gt_score": _f(info.get("gt_score")),
                "categories": info.get("categories") or [],
                "holders_count": info.get("holders", {}).get("count") if isinstance(info.get("holders"), dict) else None,
                "pools": pools,
            }
            try:
                holders = cg.onchain_top_holders(mint)
                report["onchain"]["top_holders"] = holders.get("data", [])
            except CoinGeckoError as e:
                report["missing"].append(f"CoinGecko top holders ({e.status})")
        except CoinGeckoError as e:
            report["missing"].append(f"onchain DEX data ({e})")
    else:
        report["missing"].append(
            "onchain DEX data (pools/liquidity) — set COINGECKO_API_KEY to enable")

    report["evidence"] = cg.evidence + sol.evidence
    return report


def score(report: dict) -> dict:
    """Transparent rule-based risk score: 100 minus deductions, flags listed."""
    flags: list[dict] = []

    def flag(severity: str, points: int, title: str, detail: str, source: str):
        flags.append({"severity": severity, "points": points, "title": title,
                      "detail": detail, "source": source})

    sol = report["solana"]
    if sol.get("mint_authority"):
        flag("critical", 30, "Mint authority still live",
             f"{sol['mint_authority']} can mint unlimited new supply at any time.",
             "Solana RPC getAccountInfo")
    if sol.get("freeze_authority"):
        flag("high", 15, "Freeze authority still live",
             f"{sol['freeze_authority']} can freeze holder accounts.",
             "Solana RPC getAccountInfo")

    holders = sol.get("largest_accounts") or []
    pcts = [h["pct_of_supply"] for h in holders if h.get("pct_of_supply") is not None]
    if pcts:
        if pcts[0] > 20:
            flag("high", 15, "Single account holds >20% of supply",
                 f"Largest token account holds {pcts[0]:.1f}% (may be a pool vault or "
                 "exchange wallet — verify before concluding).",
                 "Solana RPC getTokenLargestAccounts")
        top10 = sum(pcts[:10])
        if top10 > 50:
            flag("medium", 10, "Top-10 accounts hold >50% of supply",
                 f"Top 10 token accounts hold {top10:.1f}% combined (includes pool "
                 "vaults/exchanges).", "Solana RPC getTokenLargestAccounts")

    coin, onchain = report.get("coin"), report.get("onchain")
    if not coin:
        flag("medium", 10, "Not listed on CoinGecko",
             "No listed-coin record for this mint: long-tail token, thinner data, "
             "higher scam base rate.", "CoinGecko /coins/solana/contract")
    elif (coin.get("market_cap_rank") or 0) > 1000:
        flag("low", 5, "Market-cap rank below 1000",
             f"Rank #{coin['market_cap_rank']}.", "CoinGecko coin record")

    liquidity = (onchain or {}).get("total_reserve_usd")
    fdv = (onchain or {}).get("fdv_usd") or (coin or {}).get("fdv_usd")
    volume = (onchain or {}).get("volume_24h_usd") or (coin or {}).get("volume_24h_usd")
    if liquidity is not None:
        if liquidity < 10_000:
            flag("critical", 25, "Liquidity under $10k",
                 f"Total DEX reserve ${liquidity:,.0f}: exit slippage can wipe a position.",
                 "CoinGecko onchain token")
        elif liquidity < 50_000:
            flag("high", 15, "Liquidity under $50k",
                 f"Total DEX reserve ${liquidity:,.0f}.", "CoinGecko onchain token")
        elif liquidity < 250_000:
            flag("medium", 8, "Liquidity under $250k",
                 f"Total DEX reserve ${liquidity:,.0f}.", "CoinGecko onchain token")
        if fdv and liquidity > 0 and fdv / liquidity > 20:
            flag("high", 12, "FDV more than 20x liquidity",
                 f"FDV ${fdv:,.0f} vs liquidity ${liquidity:,.0f} "
                 f"({fdv / liquidity:.0f}x): paper valuation, thin exit.",
                 "CoinGecko onchain token")
        if volume is not None and liquidity > 0:
            ratio = volume / liquidity
            if ratio < 0.05:
                flag("medium", 8, "Very low turnover",
                     f"24h volume is {ratio:.1%} of liquidity: hard to exit at quoted price.",
                     "CoinGecko onchain token")
            elif ratio > 5:
                flag("medium", 8, "Suspiciously high turnover",
                     f"24h volume is {ratio:.1f}x liquidity: possible wash trading.",
                     "CoinGecko onchain token")

    change24 = (coin or {}).get("change_24h_pct")
    if change24 is not None and abs(change24) > 50:
        flag("medium", 8, "Extreme 24h move",
             f"{change24:+.1f}% in 24h.", "CoinGecko coin record")
    ath_change = (coin or {}).get("ath_change_pct")
    if ath_change is not None and ath_change < -90:
        flag("low", 5, "Down >90% from all-time high",
             f"{ath_change:.1f}% from ATH.", "CoinGecko coin record")

    gt = (onchain or {}).get("gt_score")
    if gt is not None and gt < 50:
        flag("medium", 10, "Low GeckoTerminal trust score",
             f"gt_score {gt:.0f}/100.", "CoinGecko onchain token info")

    pools = (onchain or {}).get("pools") or []
    created = [p["created_at"] for p in pools if p.get("created_at")]
    if created:
        oldest = min(created)
        try:
            age_days = (datetime.now(timezone.utc)
                        - datetime.fromisoformat(oldest.replace("Z", "+00:00"))).days
            if age_days < 7:
                flag("high", 12, "Oldest pool under 7 days old",
                     f"First pool created {oldest} ({age_days}d ago): brand-new token.",
                     "CoinGecko onchain pools")
        except ValueError:
            pass

    total = max(0, 100 - sum(f["points"] for f in flags))
    verdict = ("LOWER RISK" if total >= 80 else "MODERATE RISK" if total >= 60
               else "HIGH RISK" if total >= 40 else "EXTREME RISK")
    return {"score": total, "verdict": verdict, "flags": flags}

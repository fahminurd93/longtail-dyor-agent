"""Render the DYOR memo. Template by default; if LLM_* env vars are set, an
OpenAI-compatible model writes the narrative from the evidence JSON only
(grounded: it may not introduce figures that are not in the data)."""
from __future__ import annotations

import json
import os
import urllib.request


def fmt_usd(v) -> str:
    if v is None:
        return "n/a"
    if abs(v) >= 1e9:
        return f"${v / 1e9:,.2f}B"
    if abs(v) >= 1e6:
        return f"${v / 1e6:,.2f}M"
    if abs(v) >= 1:
        return f"${v:,.2f}"
    return f"${v:.8f}".rstrip("0")


def fmt_pct(v) -> str:
    return "n/a" if v is None else f"{v:+.2f}%"


def template_memo(report: dict, scored: dict) -> str:
    coin, onchain, sol = report.get("coin"), report.get("onchain"), report["solana"]
    name = (coin or onchain or {}).get("name") or "Unknown token"
    symbol = ((coin or onchain or {}).get("symbol") or "?").upper()
    price = (onchain or {}).get("price_usd") or (coin or {}).get("price_usd")
    lines = [
        f"# DYOR memo: {name} ({symbol})",
        "",
        f"- **Mint:** `{report['mint']}` (Solana)",
        f"- **Generated:** {report['generated_at']}",
        f"- **Risk score:** {scored['score']}/100 — **{scored['verdict']}**",
        "",
        "## Market snapshot (CoinGecko)",
        "",
        f"- Price: {fmt_usd(price)}",
    ]
    if coin:
        lines += [
            f"- Market cap: {fmt_usd(coin['market_cap_usd'])} (rank #{coin['market_cap_rank']})",
            f"- FDV: {fmt_usd(coin['fdv_usd'])}",
            f"- 24h volume: {fmt_usd(coin['volume_24h_usd'])}",
            f"- Change 24h / 7d / 30d: {fmt_pct(coin['change_24h_pct'])} / "
            f"{fmt_pct(coin['change_7d_pct'])} / {fmt_pct(coin['change_30d_pct'])}",
            f"- ATH: {fmt_usd(coin['ath_usd'])} ({fmt_pct(coin['ath_change_pct'])} from ATH)",
            f"- Categories: {', '.join(coin['categories']) or 'n/a'}",
        ]
        hist = coin.get("price_history_30d")
        if hist:
            lines.append(f"- 30d range: {fmt_usd(hist['min'])} – {fmt_usd(hist['max'])}")
    else:
        lines.append("- Not a listed CoinGecko coin (long-tail token).")
    if onchain:
        lines += [
            "",
            "## DEX liquidity (CoinGecko onchain)",
            "",
            f"- Total reserve across pools: {fmt_usd(onchain['total_reserve_usd'])}",
            f"- Onchain FDV: {fmt_usd(onchain['fdv_usd'])}",
            f"- 24h onchain volume: {fmt_usd(onchain['volume_24h_usd'])}",
        ]
        if onchain.get("gt_score") is not None:
            lines.append(f"- GeckoTerminal trust score: {onchain['gt_score']:.0f}/100")
        for p in onchain["pools"][:5]:
            lines.append(f"- Pool {p['name']} on {p['dex']}: reserve "
                         f"{fmt_usd(p['reserve_usd'])}, 24h vol {fmt_usd(p['volume_24h_usd'])}, "
                         f"24h {fmt_pct(p['price_change_24h_pct'])}")
    lines += [
        "",
        "## Authorities & holders (Solana RPC)",
        "",
        f"- Mint authority: {sol['mint_authority'] or 'revoked'}",
        f"- Freeze authority: {sol['freeze_authority'] or 'revoked'}",
        f"- Decimals: {sol['decimals']}, supply: {sol['supply_ui']:,.0f}" if sol.get("supply_ui") else "- Supply: n/a",
    ]
    holders = sol.get("largest_accounts") or []
    if holders:
        top1 = holders[0].get("pct_of_supply")
        top10 = sum(h.get("pct_of_supply") or 0 for h in holders[:10])
        lines.append(f"- Largest account: {top1:.2f}% of supply; top 10: {top10:.2f}% "
                     "(includes pool vaults / exchange wallets)")
    lines += ["", "## Risk flags", ""]
    if scored["flags"]:
        for f in scored["flags"]:
            lines.append(f"- **[{f['severity'].upper()}] {f['title']}** (-{f['points']}): "
                         f"{f['detail']} _Source: {f['source']}._")
    else:
        lines.append("- No flags triggered by the rule set. That is not a safety guarantee.")
    if report["missing"]:
        lines += ["", "## Data gaps", ""] + [f"- {m}" for m in report["missing"]]
    lines += [
        "",
        "## Evidence",
        "",
        "Every figure above comes from the calls below; re-run them to verify.",
        "",
    ]
    for e in report["evidence"]:
        lines.append(f"- {e['source']} `{e['endpoint']}` → {e['status']} at {e['fetched_at']}")
    lines += ["", "_Data by CoinGecko. Not financial advice._"]
    return "\n".join(lines)


def llm_memo(report: dict, scored: dict) -> str | None:
    """Optional grounded narrative via any OpenAI-compatible endpoint."""
    base = os.environ.get("LLM_BASE_URL")
    key = os.environ.get("LLM_API_KEY")
    model = os.environ.get("LLM_MODEL")
    if not (base and key and model):
        return None
    evidence = {k: v for k, v in report.items() if k != "evidence"}
    prompt = (
        "You are a token due-diligence analyst. Using ONLY the JSON data below, "
        "write a concise DYOR memo in Markdown: verdict first (use the given "
        "score/verdict), then market, liquidity, authorities/holders, and the "
        "top risks. Every figure must come from the data; if data is missing, "
        "say so. Never invent numbers, never give financial advice, end with "
        "'Data by CoinGecko. Not financial advice.'\n\n"
        f"Score: {json.dumps(scored)}\nData: {json.dumps(evidence, default=str)[:12000]}")
    payload = json.dumps({"model": model, "temperature": 0.2,
                          "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=payload,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = json.loads(resp.read().decode())
    return body["choices"][0]["message"]["content"].strip()

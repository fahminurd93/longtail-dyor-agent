"""CLI: python -m dyor_agent <mint-address|ticker> [--json out.json] [--llm]"""
from __future__ import annotations

import argparse
import json
import sys

from .analyze import gather, resolve_mint, score
from .coingecko import CoinGecko
from .memo import llm_memo, template_memo
from .solana import Solana


def run(query: str, use_llm: bool = False) -> tuple[dict, dict, str]:
    cg, sol = CoinGecko(), Solana()
    mint, coin_id = resolve_mint(cg, query)
    report = gather(cg, sol, mint, coin_id)
    scored = score(report)
    memo = None
    if use_llm:
        try:
            memo = llm_memo(report, scored)
        except Exception as e:  # fall back to the deterministic memo
            print(f"LLM memo failed ({e}); using template memo", file=sys.stderr)
    return report, scored, memo or template_memo(report, scored)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dyor_agent",
        description="Solana token due-diligence agent powered by CoinGecko data")
    parser.add_argument("query", help="Solana mint address, ticker, or coin name")
    parser.add_argument("--json", metavar="PATH", help="also write the evidence JSON here")
    parser.add_argument("--llm", action="store_true",
                        help="write the memo with the configured LLM (LLM_* env vars)")
    parser.add_argument("--serve", type=int, metavar="PORT",
                        help="serve the web UI on this port instead of running the CLI")
    args = parser.parse_args(argv)
    if args.serve:
        from .web import serve
        serve(args.serve)
        return 0
    report, scored, memo = run(args.query, use_llm=args.llm)
    print(memo)
    if args.json:
        with open(args.json, "w") as fh:
            json.dump({"report": report, "score": scored}, fh, indent=2, default=str)
        print(f"\nEvidence JSON written to {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

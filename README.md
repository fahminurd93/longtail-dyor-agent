# LongTail DYOR Agent

A Solana token due-diligence agent grounded in **CoinGecko data**. Paste a mint
address (or a ticker) and it gathers price history, market cap/FDV, DEX pool
liquidity, holder concentration, and mint/freeze authorities, then writes a
short DYOR memo with a transparent 0–100 risk score — **every figure cites the
API call that produced it**, and missing data is reported as missing, never
invented.

Built for the CoinGecko × Superteam "Long Tail" hackathon (AI Agents track),
1–15 December 2026. Data by [CoinGecko](https://www.coingecko.com/en/api).

![LongTail DYOR Agent web UI](docs/screenshots/landing.png)

A listed token with deep liquidity scores high — BONK, 83/100 LOWER RISK
(the one HIGH flag: FDV 132× its DEX liquidity):

![BONK analysis — 83/100 LOWER RISK](docs/screenshots/result-bonk.png)

A brand-new long-tail token scores low — SNOWFALL, 35/100 EXTREME RISK
(not listed, $1.7k liquidity, pool created the same day, gt_score 38/100):

![SNOWFALL analysis — 35/100 EXTREME RISK](docs/screenshots/result-risky.png)

## Quick start

No dependencies — Python 3.10+ standard library only.

```bash
git clone <this-repo> && cd longtail-dyor-agent
cp .env.example .env   # add your CoinGecko API key (optional but recommended)

# CLI: mint address or ticker
python3 -m dyor_agent DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263   # BONK
python3 -m dyor_agent BONK --json evidence.json

# Web UI
python3 -m dyor_agent - --serve 8000   # then open http://localhost:8000
```

Environment variables are read from the shell (export them or use your
platform's env settings); see `.env.example`. Keys are never hardcoded and
never printed.

| Variable | Purpose |
|---|---|
| `COINGECKO_API_KEY` | CoinGecko key. Enables onchain DEX endpoints (pools, liquidity, top holders). Without it, listed-coin data + Solana RPC still work. |
| `COINGECKO_PLAN` | `pro` (Analyst/Lite/Pro, default) or `demo` (free Demo plan). |
| `SOLANA_RPC_URL` | Your Solana RPC. Default public endpoint rate-limits holder queries. |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | Optional OpenAI-compatible model that writes the memo narrative from the evidence JSON only. Without it, a deterministic template memo is used. Add `--llm` on the CLI. |

## How CoinGecko API is used

CoinGecko data is the core of the product — the score, the memo, and the UI
are all driven by it:

- `GET /coins/solana/contract/{mint}` — listed-coin record: price, market cap
  and rank, FDV, 24h volume, 24h/7d/30d change, ATH distance, categories.
- `GET /coins/{id}/market_chart` — 30-day price history (range + sparkline).
- `GET /search` + `GET /coins/{id}` — resolve a ticker/name to its Solana mint.
- `GET /onchain/networks/solana/tokens/{mint}` — onchain price, FDV, market
  cap, **total DEX reserve (liquidity)**, 24h onchain volume.
- `GET /onchain/networks/solana/tokens/{mint}/pools` — per-pool reserve,
  volume, price change, transaction counts, pool age, DEX.
- `GET /onchain/networks/solana/tokens/{mint}/info` — GeckoTerminal trust
  score (`gt_score`), categories, holder count.
- `GET /onchain/networks/solana/tokens/{mint}/top_holders` — top holders.

Every call is logged into an evidence bundle (endpoint, HTTP status,
timestamp) attached to the memo and the `--json` output, so any figure can be
re-verified by re-running the call. CoinGecko attribution is shown in the CLI
memo and the web UI footer.

## How Solana is used

The agent reads Solana mainnet directly over JSON-RPC for the facts market
data can't tell you:

- `getAccountInfo` (jsonParsed) on the mint — **mint authority** and **freeze
  authority** (live authority = someone can print supply or freeze wallets),
  decimals, total supply, token program (SPL vs Token-2022).
- `getTokenLargestAccounts` — top-20 token accounts and their share of
  supply, for holder-concentration flags (labeled honestly: pool vaults and
  exchange wallets are included).

## Risk model

Score starts at 100; each triggered rule deducts points and adds a flag with
its source. Rules include: live mint authority (−30), live freeze authority
(−15), largest account >20% of supply (−15), top-10 >50% (−10), liquidity
<$10k (−25) / <$50k (−15) / <$250k (−8), FDV >20× liquidity (−12), turnover
<5% or >500% of liquidity (−8), not listed on CoinGecko (−10), rank >1000
(−5), ±50% 24h move (−8), >90% below ATH (−5), `gt_score` <50 (−10), oldest
pool <7 days (−12). Verdicts: ≥80 LOWER RISK, ≥60 MODERATE, ≥40 HIGH,
otherwise EXTREME. The rule set lives in `dyor_agent/analyze.py` and is unit
tested in `tests/`.

## Architecture

```
dyor_agent/
  coingecko.py  CoinGecko REST client (pro/demo/keyless) + evidence log
  solana.py     Solana JSON-RPC client (mint info, largest accounts)
  analyze.py    data gathering, risk flags, scoring
  memo.py       template memo + optional grounded LLM narrative
  cli.py        command-line interface
  web.py        zero-dependency web UI (stdlib http.server)
tests/          scoring rule tests (no network)
```

## Tests

```bash
python3 -m pytest tests/   # or: python3 -c "import tests.test_analyze as t; ..."
```

## Limitations

- Holder concentration includes pool vaults/exchange wallets; flags say so.
- Keyless mode has no DEX liquidity data (CoinGecko onchain endpoints require
  a key) — the memo lists this under "Data gaps" instead of guessing.
- A high score means "no rule triggered", not "safe". Not financial advice.

## License

MIT

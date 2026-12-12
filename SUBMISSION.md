# Superteam submission checklist — Long Tail: AI Agents with Coingecko Data

Listing: https://superteam.fun/earn/listing/long-tail-ai-agents-with-coingecko-data/
Prizes: 1st $3,000 / 2nd $2,000 / 3rd $1,250 USDC (+ API plans; 4th–5th plan only)
Results: 22 Dec 2026. One project, one track. Built 1–15 Dec 2026 (this repo: 12 Dec).

## Deadlines (WIB)
- [ ] Analyst access form: Sun 13 Dec 06:59 WIB (12 Dec 23:59 UTC) — tally.so/r/4arjxO
- [ ] Project submission on Superteam Earn: Wed 16 Dec 06:59 WIB (15 Dec 23:59 UTC)

## Required by listing
- [ ] Live app/demo link (or repo link if no UI — we have a web UI; deploy or link repo)
- [ ] Public GitHub repo (push this directory; check no keys in history)
- [ ] Demo video ≤3 min, anyone-with-link (see DEMO-SCRIPT.md)
- [ ] README: setup + .env.example ✓, "How Coingecko API is used" ✓,
      "How Solana is used" ✓, 2–4 screenshots/GIFs (TODO), built-from-1-Dec note ✓
- [ ] CoinGecko attribution wherever data shown ✓ (memo + UI footer)

## Before submit
- [ ] Analyst key received by email → test onchain pools/holders end-to-end
- [ ] Screenshots into README
- [ ] Video recorded + uploaded
- [ ] Repo pushed public (GitHub fahminurd93)
- [ ] Confirm whether submission burns 1 Superteam credit (account: 3 credits)
- [ ] Bos final "gas" — do not submit before that

## Draft submission text
**LongTail DYOR Agent** — paste a Solana mint address or ticker; the agent
gathers CoinGecko price history, market cap/FDV, DEX pool liquidity and top
holders, reads mint/freeze authorities and holder concentration from Solana
RPC, and returns a 0–100 risk score plus a DYOR memo where every figure cites
the API call behind it. Missing data is reported as missing, never invented.
CLI + zero-dependency web UI; optional LLM narrative grounded in the evidence
JSON. Data by CoinGecko.

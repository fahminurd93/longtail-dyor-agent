# Demo video script (≤3 min) — LongTail DYOR Agent

Record screen + voiceover (English). Target 2:30. Upload YouTube (unlisted ok,
anyone-with-link) or Loom; link goes in the Superteam submission.

| Time | Screen | Say |
|---|---|---|
| 0:00–0:20 | Landing page | "Every day hundreds of new Solana tokens launch. Checking one properly means five tabs: price, liquidity, holders, mint authority. LongTail DYOR Agent does it in one paste, grounded in CoinGecko data." |
| 0:20–0:45 | Paste a long-tail mint (pick a fresh/risky one live), run | "I paste a mint address. The agent pulls CoinGecko's listed-coin record and 30-day history, onchain DEX pools and total liquidity, top holders, and reads the mint account directly from Solana RPC." |
| 0:45–1:30 | Result page: score, flags | Walk the flags: "Score 38, HIGH RISK. Mint authority still live — Solana RPC. Liquidity under $10k against a six-figure FDV — CoinGecko onchain. Oldest pool is two days old. Every flag names its source." |
| 1:30–2:00 | Run BONK (or JUP) for contrast | "Same agent on an established token: authorities revoked, deep liquidity, score in the 90s. The difference is the data, not my opinion." |
| 2:00–2:30 | Evidence section + memo + CLI quick shot | "Every figure links to the exact API call, with status and timestamp, so anyone can re-verify. The memo is written from that evidence only — missing data is reported as missing, never invented. CLI and web UI, zero dependencies, CoinGecko key via env." |
| 2:30–2:45 | Repo/README | "Public repo, README has setup, how CoinGecko and Solana are used. Data by CoinGecko. Not financial advice." |

Prep before recording:
- [ ] CoinGecko Analyst key in env (onchain pools must show)
- [ ] Pick the risky example mint the same day (fresh pool, live mint authority)
- [ ] Browser zoom 110–125%, dark UI reads well
- [ ] Screenshots for README: landing, risky result, clean result, evidence (2–4)

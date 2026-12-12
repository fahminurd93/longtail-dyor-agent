"""Zero-dependency web UI (stdlib http.server).

Run: python -m dyor_agent --serve 8000   (query argument is ignored in serve mode
when passed as '-'), or: python -c "from dyor_agent.web import serve; serve(8000)"
"""
from __future__ import annotations

import html
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .cli import run
from .memo import fmt_pct, fmt_usd

EXAMPLES = [
    ("BONK", "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"),
    ("dogwifhat", "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm"),
    ("Jupiter", "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"),
]

CSS = """
body{font-family:system-ui,sans-serif;max-width:880px;margin:2rem auto;padding:0 1rem;
background:#0b0f14;color:#e6edf3}
a{color:#4cc38a} .card{background:#12181f;border:1px solid #22303c;border-radius:12px;
padding:1rem 1.25rem;margin:1rem 0} input{width:70%;padding:.6rem;border-radius:8px;
border:1px solid #22303c;background:#0b0f14;color:#e6edf3}
button{padding:.6rem 1.2rem;border-radius:8px;border:0;background:#4cc38a;color:#04120a;
font-weight:600;cursor:pointer} table{width:100%;border-collapse:collapse}
td,th{padding:.35rem .5rem;border-bottom:1px solid #22303c;text-align:left}
.score{font-size:2.6rem;font-weight:800} .sev-critical{color:#ff6b6b}.sev-high{color:#ffa94d}
.sev-medium{color:#ffd43b}.sev-low{color:#a9c6de} code{word-break:break-all}
footer{color:#8b98a5;font-size:.85rem;margin:2rem 0} pre{white-space:pre-wrap}
"""


def _sparkline(series: list[float]) -> str:
    if len(series) < 2:
        return ""
    lo, hi = min(series), max(series)
    span = (hi - lo) or 1
    pts = " ".join(f"{i * 560 / (len(series) - 1):.1f},{58 - (v - lo) / span * 54:.1f}"
                   for i, v in enumerate(series))
    return (f'<svg width="560" height="62" viewBox="0 0 560 62">'
            f'<polyline fill="none" stroke="#4cc38a" stroke-width="2" points="{pts}"/></svg>')


def render_home() -> str:
    examples = " · ".join(f'<a href="/analyze?q={m}">{n}</a>' for n, m in EXAMPLES)
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>LongTail DYOR Agent</title><style>{CSS}</style></head><body>
<h1>LongTail DYOR Agent</h1>
<p>Solana token due diligence grounded in CoinGecko data: price history, DEX
liquidity, holder concentration, mint/freeze authorities, and a transparent
risk score where every figure links to the call that produced it.</p>
<form action="/analyze" method="get">
<input name="q" placeholder="Solana mint address or ticker (e.g. BONK)" required>
<button type="submit">Run DYOR</button></form>
<p>Try: {examples}</p>
<footer>Data by <a href="https://www.coingecko.com/en/api">CoinGecko</a> ·
Solana mainnet RPC · Not financial advice.</footer></body></html>"""


def render_result(report: dict, scored: dict, memo: str) -> str:
    coin, onchain, sol = report.get("coin"), report.get("onchain"), report["solana"]
    name = html.escape((coin or onchain or {}).get("name") or "Unknown token")
    symbol = html.escape(((coin or onchain or {}).get("symbol") or "?").upper())
    price = (onchain or {}).get("price_usd") or (coin or {}).get("price_usd")
    flags = "".join(
        f'<tr><td class="sev-{f["severity"]}">{f["severity"].upper()}</td>'
        f'<td><b>{html.escape(f["title"])}</b> (-{f["points"]})<br>'
        f'{html.escape(f["detail"])}<br><small>Source: {html.escape(f["source"])}</small></td></tr>'
        for f in scored["flags"]) or '<tr><td colspan="2">No flags triggered. Not a safety guarantee.</td></tr>'
    pools = ""
    if onchain and onchain["pools"]:
        rows = "".join(
            f"<tr><td>{html.escape(p['name'] or '')}</td><td>{html.escape(p['dex'] or '')}</td>"
            f"<td>{fmt_usd(p['reserve_usd'])}</td><td>{fmt_usd(p['volume_24h_usd'])}</td>"
            f"<td>{fmt_pct(p['price_change_24h_pct'])}</td></tr>" for p in onchain["pools"][:8])
        pools = (f'<div class="card"><h2>DEX pools (CoinGecko onchain)</h2><table>'
                 f"<tr><th>Pool</th><th>DEX</th><th>Reserve</th><th>24h volume</th><th>24h</th></tr>"
                 f"{rows}</table></div>")
    spark = ""
    if coin and coin.get("price_history_30d"):
        spark = ('<div class="card"><h2>30d price (CoinGecko)</h2>'
                 + _sparkline(coin["price_history_30d"]["series"]) + "</div>")
    missing = ""
    if report["missing"]:
        missing = ('<div class="card"><h2>Data gaps</h2><ul>'
                   + "".join(f"<li>{html.escape(m)}</li>" for m in report["missing"])
                   + "</ul></div>")
    evidence = "".join(
        f"<li>{html.escape(e['source'])} <code>{html.escape(e['endpoint'])}</code> "
        f"→ {e['status']} at {html.escape(e['fetched_at'])}</li>" for e in report["evidence"])
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{name} ({symbol}) — DYOR</title><style>{CSS}</style></head><body>
<p><a href="/">← New analysis</a></p>
<h1>{name} ({symbol})</h1>
<p><code>{html.escape(report['mint'])}</code> · Solana · {html.escape(report['generated_at'])}</p>
<div class="card"><span class="score">{scored['score']}/100</span>
<b>{scored['verdict']}</b><br>Price {fmt_usd(price)}
{f"· Market cap {fmt_usd(coin['market_cap_usd'])} (rank #{coin['market_cap_rank']})" if coin else "· Not listed on CoinGecko"}
{f"· Liquidity {fmt_usd(onchain['total_reserve_usd'])}" if onchain else ""}
<br>Mint authority: {html.escape(sol['mint_authority'] or 'revoked')} ·
Freeze authority: {html.escape(sol['freeze_authority'] or 'revoked')}</div>
{spark}{pools}
<div class="card"><h2>Risk flags</h2><table>{flags}</table></div>
{missing}
<div class="card"><h2>Memo</h2><pre>{html.escape(memo)}</pre></div>
<div class="card"><h2>Evidence</h2><ul>{evidence}</ul></div>
<footer>Data by <a href="https://www.coingecko.com/en/api">CoinGecko</a> ·
Solana mainnet RPC · Not financial advice.</footer></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = render_home()
        elif parsed.path == "/analyze":
            query = (parse_qs(parsed.query).get("q") or [""])[0]
            try:
                report, scored, memo = run(query, use_llm=bool(os.environ.get("LLM_API_KEY")))
                body = render_result(report, scored, memo)
            except Exception as e:
                body = (f"<!doctype html><style>{CSS}</style><h1>Analysis failed</h1>"
                        f"<p>{html.escape(str(e))}</p><p><a href='/'>← Back</a></p>")
        else:
            self.send_response(404)
            self.end_headers()
            return
        payload = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):  # keep the console clean
        pass


def serve(port: int = 8000):
    print(f"LongTail DYOR Agent on http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()

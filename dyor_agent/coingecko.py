"""CoinGecko API client (REST).

Modes, selected by environment:
  COINGECKO_API_KEY set + COINGECKO_PLAN=pro   -> pro-api.coingecko.com, x-cg-pro-api-key
  COINGECKO_API_KEY set + COINGECKO_PLAN=demo  -> api.coingecko.com,     x-cg-demo-api-key
  no key                                       -> api.coingecko.com keyless (limited
                                                  endpoints only; onchain endpoints 401)

Every call is recorded in ``self.evidence`` (endpoint, status, timestamp) so the
memo can cite exactly where each figure came from.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

NETWORK = "solana"  # CoinGecko onchain network id for Solana


class CoinGeckoError(Exception):
    def __init__(self, status: int, message: str, path: str):
        super().__init__(f"CoinGecko {status} on {path}: {message}")
        self.status = status
        self.path = path


class CoinGecko:
    def __init__(self, api_key: str | None = None, plan: str | None = None):
        self.api_key = api_key if api_key is not None else os.environ.get("COINGECKO_API_KEY")
        self.plan = (plan or os.environ.get("COINGECKO_PLAN") or "pro").lower()
        if self.api_key and self.plan == "pro":
            self.base = "https://pro-api.coingecko.com/api/v3"
            self.header = ("x-cg-pro-api-key", self.api_key)
        elif self.api_key:
            self.base = "https://api.coingecko.com/api/v3"
            self.header = ("x-cg-demo-api-key", self.api_key)
        else:
            self.base = "https://api.coingecko.com/api/v3"
            self.header = None
        self.evidence: list[dict] = []

    @property
    def has_key(self) -> bool:
        return bool(self.api_key)

    def get(self, path: str, params: dict | None = None, retries: int = 2):
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        last_exc: Exception | None = None
        for attempt in range(retries + 1):
            req = urllib.request.Request(url, headers={"accept": "application/json",
                                                        "User-Agent": "longtail-dyor-agent/0.1"})
            if self.header:
                req.add_header(*self.header)
            started = datetime.now(timezone.utc).isoformat()
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    body = json.loads(resp.read().decode())
                    self.evidence.append({"source": "CoinGecko API", "endpoint": path,
                                          "params": params or {}, "status": resp.status,
                                          "fetched_at": started})
                    return body
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:300]
                self.evidence.append({"source": "CoinGecko API", "endpoint": path,
                                      "params": params or {}, "status": e.code,
                                      "fetched_at": started})
                if e.code == 429 and attempt < retries:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise CoinGeckoError(e.code, detail, path) from None
            except (urllib.error.URLError, TimeoutError) as e:
                last_exc = e
                if attempt < retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
        raise CoinGeckoError(0, f"network error: {last_exc}", path)

    # --- coin (listed) endpoints -------------------------------------------
    def coin_by_contract(self, mint: str) -> dict | None:
        """Listed-coin record for a Solana mint, or None if not listed."""
        try:
            return self.get(f"/coins/{NETWORK}/contract/{mint}", {
                "localization": "false", "tickers": "false", "market_data": "true",
                "community_data": "false", "developer_data": "false", "sparkline": "false"})
        except CoinGeckoError as e:
            if e.status in (400, 404):
                return None
            raise

    def search(self, query: str) -> list[dict]:
        return self.get("/search", {"query": query}).get("coins", [])

    def coin(self, coin_id: str) -> dict:
        return self.get(f"/coins/{coin_id}", {
            "localization": "false", "tickers": "false", "market_data": "true",
            "community_data": "false", "developer_data": "false", "sparkline": "false"})

    def market_chart(self, coin_id: str, days: int = 30) -> dict:
        return self.get(f"/coins/{coin_id}/market_chart",
                        {"vs_currency": "usd", "days": days})

    def category_markets(self, category_id: str, per_page: int = 5) -> list[dict]:
        return self.get("/coins/markets", {
            "vs_currency": "usd", "category": category_id, "order": "market_cap_desc",
            "per_page": per_page, "page": 1, "sparkline": "false"})

    # --- onchain (DEX) endpoints; require an API key ------------------------
    def onchain_token(self, mint: str) -> dict:
        return self.get(f"/onchain/networks/{NETWORK}/tokens/{mint}")

    def onchain_token_info(self, mint: str) -> dict:
        return self.get(f"/onchain/networks/{NETWORK}/tokens/{mint}/info")

    def onchain_pools(self, mint: str, page: int = 1) -> dict:
        return self.get(f"/onchain/networks/{NETWORK}/tokens/{mint}/pools",
                        {"page": page})

    def onchain_top_holders(self, mint: str) -> dict:
        return self.get(f"/onchain/networks/{NETWORK}/tokens/{mint}/top_holders")

    def onchain_pool_ohlcv(self, pool: str, limit: int = 30) -> dict:
        return self.get(f"/onchain/networks/{NETWORK}/pools/{pool}/ohlcv/day",
                        {"limit": limit, "currency": "usd"})

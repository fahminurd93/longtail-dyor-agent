"""Minimal Solana JSON-RPC client: mint authorities, supply, largest holders.

This is the onchain ground truth that complements CoinGecko market data:
whether mint/freeze authority is still live, and how concentrated the
largest token accounts are.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_RPC = "https://api.mainnet-beta.solana.com"


class SolanaError(Exception):
    pass


class Solana:
    def __init__(self, rpc_url: str | None = None):
        self.rpc_url = rpc_url or os.environ.get("SOLANA_RPC_URL") or DEFAULT_RPC
        self.evidence: list[dict] = []

    def call(self, method: str, params: list, retries: int = 3):
        payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                              "params": params}).encode()
        last = None
        for attempt in range(retries + 1):
            req = urllib.request.Request(self.rpc_url, data=payload, headers={
                "Content-Type": "application/json",
                "User-Agent": "longtail-dyor-agent/0.1"})
            started = datetime.now(timezone.utc).isoformat()
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    body = json.loads(resp.read().decode())
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < retries:
                    time.sleep(3 * (attempt + 1))
                    continue
                raise SolanaError(f"{method}: HTTP {e.code}") from None
            except (urllib.error.URLError, TimeoutError) as e:
                last = e
                time.sleep(1.5 * (attempt + 1))
                continue
            self.evidence.append({"source": "Solana RPC", "endpoint": method,
                                  "params": params, "status": 200 if "result" in body else body.get("error", {}).get("code"),
                                  "fetched_at": started})
            if "error" in body:
                err = body["error"]
                if err.get("code") == 429 and attempt < retries:
                    time.sleep(3 * (attempt + 1))
                    continue
                raise SolanaError(f"{method}: {err.get('message')}")
            return body["result"]
        raise SolanaError(f"{method}: network error {last}")

    def mint_info(self, mint: str) -> dict:
        """Parsed mint account: authorities, decimals, supply, token program."""
        result = self.call("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
        value = result.get("value")
        if not value:
            raise SolanaError(f"mint account {mint} not found on Solana mainnet")
        parsed = value["data"].get("parsed", {})
        if parsed.get("type") != "mint":
            raise SolanaError(f"{mint} is not a mint account (type={parsed.get('type')})")
        info = parsed["info"]
        return {
            "mint": mint,
            "program": value["data"].get("program"),
            "decimals": info.get("decimals"),
            "supply_raw": info.get("supply"),
            "mint_authority": info.get("mintAuthority"),
            "freeze_authority": info.get("freezeAuthority"),
            "is_initialized": info.get("isInitialized"),
            "slot": result["context"]["slot"],
        }

    def largest_accounts(self, mint: str) -> list[dict]:
        """Top-20 token accounts by balance (includes pool vaults / CEX wallets)."""
        result = self.call("getTokenLargestAccounts", [mint])
        return [{"address": a["address"], "ui_amount": a.get("uiAmount"),
                 "raw_amount": a.get("amount")} for a in result.get("value", [])]

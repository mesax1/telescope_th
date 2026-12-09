"""Minimal client for the Telescope Snowflake MCP proxy (streamable HTTP, JSON-RPC)."""
import json
import os
import itertools
import httpx

def _load_env():
    path = os.path.join(os.path.dirname(__file__), "..", ".env")
    if os.path.exists(path):
        for line in open(path):
            if "=" in line and not line.startswith("#"):
                k, v = line.strip().split("=", 1)
                os.environ.setdefault(k, v)


_load_env()
URL = os.environ.get("MCP_URL", "https://mcp-proxy.dev.telescope.vc/snowflake")


class MCP:
    def __init__(self, token=None, timeout=300):
        token = token or os.environ["MCP_BEARER_TOKEN"]
        self.http = httpx.Client(timeout=timeout, headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        })
        self.ids = itertools.count(1)
        self.session = None
        self._init()

    def _post(self, payload):
        headers = {"Mcp-Session-Id": self.session} if self.session else {}
        r = self.http.post(URL, json=payload, headers=headers)
        r.raise_for_status()
        if "mcp-session-id" in r.headers:
            self.session = r.headers["mcp-session-id"]
        if not r.content:
            return None
        if r.headers.get("content-type", "").startswith("text/event-stream"):
            out = None
            for line in r.text.splitlines():
                if line.startswith("data:"):
                    msg = json.loads(line[5:].strip())
                    if "id" in msg:
                        out = msg
            return out
        return r.json()

    def _rpc(self, method, params=None):
        msg = self._post({"jsonrpc": "2.0", "id": next(self.ids), "method": method, "params": params or {}})
        if msg and "error" in msg:
            raise RuntimeError(msg["error"])
        return msg["result"]

    def _init(self):
        self._rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                                 "clientInfo": {"name": "take-home-client", "version": "0.1"}})
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def tools(self):
        return self._rpc("tools/list")["tools"]

    def call(self, name, **args):
        res = self._rpc("tools/call", {"name": name, "arguments": args})
        texts = [c.get("text", "") for c in res.get("content", []) if c.get("type") == "text"]
        if res.get("isError"):
            raise RuntimeError("\n".join(texts))
        return res, "\n".join(texts)

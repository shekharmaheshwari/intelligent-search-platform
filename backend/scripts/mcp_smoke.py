#!/usr/bin/env python3
# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Smoke-test the ISP MCP endpoint the way an agent would use it.

    export ISP_API_KEY=isp_...            # from POST /v1/indexes/{id}/api-keys
    python scripts/mcp_smoke.py "romantic gift for her"
    python scripts/mcp_smoke.py perfume --url https://search.example.com/mcp

    # A Site Builder page with AI agents on needs no key:
    python scripts/mcp_smoke.py perfume --url http://localhost:8001/mcp/pages/<page id>

Runs: initialize → tools/list → describe_index → list_filters → search →
get_document (first result) → compare (first two results). Needs only httpx.
The key is read from the environment and never printed.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import httpx

PROTOCOL = "2025-06-18"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", nargs="?", default="gift")
    ap.add_argument("--url", default=os.environ.get("ISP_MCP_URL", "http://localhost:8001/mcp"))
    args = ap.parse_args()
    key = os.environ.get("ISP_API_KEY")
    public_page = "/mcp/pages/" in args.url
    if not key and not public_page:
        print("Set ISP_API_KEY to an ISP API key (not needed for /mcp/pages/<id>).", file=sys.stderr)
        return 2

    headers = {"accept": "application/json, text/event-stream",
               "content-type": "application/json", "mcp-protocol-version": PROTOCOL}
    if key and not public_page:
        headers["authorization"] = f"Bearer {key}"
    n = 0

    def rpc(client: httpx.Client, method: str, params: dict | None = None) -> dict:
        nonlocal n
        n += 1
        body = {"jsonrpc": "2.0", "id": n, "method": method, **({"params": params} if params else {})}
        r = client.post(args.url, json=body, headers=headers)
        if r.status_code != 200:
            raise SystemExit(f"{method}: HTTP {r.status_code} {r.text[:200]}")
        data = r.json()
        if "error" in data:
            raise SystemExit(f"{method}: {data['error']}")
        return data["result"]

    def call(client: httpx.Client, tool: str, arguments: dict | None = None) -> dict:
        res = rpc(client, "tools/call", {"name": tool, "arguments": arguments or {}})
        if res.get("isError"):
            raise SystemExit(f"{tool}: {res['content'][0]['text']}")
        out = res.get("structuredContent", {})
        print(f"\n## {tool} {json.dumps(arguments or {})}\n{json.dumps(out, indent=2)[:1500]}")
        return out

    with httpx.Client(timeout=30) as c:
        init = rpc(c, "initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                     "clientInfo": {"name": "isp-mcp-smoke", "version": "1"}})
        print("server:", init.get("serverInfo"))
        print("tools:", [t["name"] for t in rpc(c, "tools/list")["tools"]])
        call(c, "describe_index")
        call(c, "list_filters")
        results = call(c, "search", {"query": args.query, "limit": 5})["results"]
        if results:
            call(c, "get_document", {"id": results[0]["id"]})
        if len(results) >= 2:
            call(c, "compare", {"ids": [results[0]["id"], results[1]["id"]]})
    print("\nOK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

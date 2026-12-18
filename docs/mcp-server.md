# MCP server: ISP search for AI agents

ISP exposes read-only search tools over the [Model Context Protocol](https://modelcontextprotocol.io) (MCP), so an AI agent can search an index, read item details and compare items, without scraping pages.

- **Endpoints:** `POST /mcp` (with an API key) and `POST /mcp/pages/{page}` (public, for Site Builder pages with AI agents on), on the ISP API. Streamable HTTP transport, JSON responses, stateless.
- **Auth:** on `/mcp`, an ISP API key sent as `Authorization: Bearer isp_…` (or `X-API-Key`). The key, or the page, decides which index the agent can read; the agent cannot choose another index.
- **Read-only:** no tool changes data. Every tool is marked `readOnlyHint`.

## Two ways in

| Endpoint | Who it's for | Auth | Index |
|---|---|---|---|
| `POST /mcp` | Your own or partner agents | ISP API key | The key's index |
| `POST /mcp/pages/{page}` | Any shopping agent visiting a store page | None (rate limited per client) | The Site Builder page's index |

The page endpoint exists only while the store owner has **AI agents** turned on for that page (below). It serves the same data shoppers already see through the page's public search.

## Site Builder: AI agents for a store page

1. Open the page in the Site Builder and publish it.
2. Click **AI agents** in the top bar and switch it **On**.
3. The panel shows:
   - the page's **MCP endpoint**, `…/mcp/pages/{page id}`
   - its **agent discovery** document, `…/agents/pages/{page id}`: name, description, MCP URL, transport, tools and limits, as JSON
   - a ready-made `claude mcp add` command to try it

While it's on, the published page includes `<link rel="alternate" type="application/json" title="AI agent access (MCP)" href="…/agents/pages/{page id}">`, so an agent visiting the page can find the endpoint. Switching it off removes the link and closes the endpoint within 15 seconds.

Admin API: `GET` / `PUT /v1/pages/{page}/agents` with `{"enabled": true}`. Pipeline (multi-index) pages are not supported yet. Set `ISP_PUBLIC_API_URL` (e.g. `https://api.shop.example`) so the URLs shown to agents use your public address rather than the request's host.

## Tools

| Tool | What it does |
|---|---|
| `describe_index` | Name, description and document count of the key's index. Call first. |
| `list_filters` | Fields the agent can filter on, with their most common exact values and counts. |
| `search` | Hybrid keyword + meaning-based search with typo tolerance, synonyms, boost rules and learned ranking. `filters` take exact values, e.g. `{"category": ["fragrances"]}` (OR within a field, AND across fields). Returns short results with stable `id`s. Up to 20 per page. |
| `get_document` | All indexed fields of one item, by `id`. |
| `compare` | 2–5 items lined up field by field, plus the fields that differ. Uses indexed data only. |

Results drop embeddings and internal fields and shorten long text, because agents pay for every token they read. Unknown filter fields return a short error listing the valid ones.

## Set up

1. **Create an API key** for the index (signed in as an admin; the admin UI has no API Keys screen yet):

   ```bash
   curl -X POST http://localhost:8001/v1/indexes/<index-id>/api-keys \
     -H "Authorization: Bearer <admin token>" -H "Content-Type: application/json" \
     -d '{"label": "my-agent"}'
   ```

   Copy the `key` from the response; it is shown once. Revoke it with `DELETE /v1/indexes/<index-id>/api-keys/<key id>`; access stops within 30 seconds.
2. **Check the endpoint:**

   ```bash
   export ISP_API_KEY=isp_...
   python backend/scripts/mcp_smoke.py "gift for my wife"
   ```

3. **Connect an agent.**

   **Claude Code**

   ```bash
   claude mcp add --transport http isp http://localhost:8001/mcp \
     --header "Authorization: Bearer $ISP_API_KEY"
   ```

   **Claude Desktop, or any client that only runs local (stdio) servers**: bridge with `mcp-remote`:

   ```json
   {
     "mcpServers": {
       "isp": {
         "command": "npx",
         "args": ["mcp-remote", "http://localhost:8001/mcp",
                  "--header", "Authorization: Bearer ${ISP_API_KEY}"],
         "env": { "ISP_API_KEY": "isp_..." }
       }
     }
   }
   ```

   **MCP Inspector** (to try tools by hand): `npx @modelcontextprotocol/inspector`, choose *Streamable HTTP*, URL `http://localhost:8001/mcp`, and add the `Authorization` header.

   Hosted agents (ChatGPT connectors, Claude.ai custom connectors, shopping agents) need a public **HTTPS** URL for `/mcp`, e.g. behind your reverse proxy.

## Configuration

| Variable | Default | Effect |
|---|---|---|
| `MCP_ENABLED` | `true` | `false` removes the `/mcp` route. |
| `ISP_PUBLIC_API_URL` | request origin | Public API address used in the MCP and discovery URLs shown to agents. |
| `MCP_TRUSTED_PROXIES` | empty | Comma-separated IPs of your reverse proxies. Only requests from these may set `X-Real-IP` / `X-Forwarded-For` for per-client rate limits; otherwise the connecting address is used. |
| `MCP_ALLOWED_HOSTS` | empty | Comma-separated Host-header allowlist (DNS-rebinding protection) when ISP runs behind a known domain. |

Limits: 120 requests per minute per key on `/mcp`, 60 per minute per client address on a page endpoint (needs Redis; fails open without it). Each tool call writes one log line with the tool, index, key id, duration and arguments — never the key itself.

## Personal shopping agents (Meta Muse and the Personal Agent Protocol)

Personal agents such as Meta's Muse are starting to shop on behalf of users. The Personal Agent Protocol (PAP), drafted by Sierra and Meta, lets a business tell agents how to reach it: through its website, an API such as **MCP** or OpenAPI, or its own agent. PAP is OAuth-based and read-only by default; payments are a planned extension. Meta has also announced a Muse connector program in developer preview.

This is the API half of that picture: a store running ISP can turn on **AI agents** for a Site Builder page and give agents its public MCP endpoint and discovery document. What it does **not** do yet:

- **OAuth.** The page endpoint is public and read-only; `/mcp` uses an ISP API key. PAP and hosted connector programs expect OAuth; that is the next step once the PAP specification settles.
- **Actions.** No cart or checkout tools. Purchases belong on the merchant's own checkout, with human approval, and price and stock confirmed at that moment rather than taken from the index.
- **Registration.** Listing a store with Muse or another agent platform is done in that platform's developer program, not in ISP.

- **A standard discovery format.** The discovery document and page link are ISP's own format until PAP defines one.

Check the current PAP specification and each agent platform's connector documentation before relying on these details; both are early and changing.

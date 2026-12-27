# Architecture

React Genie UI -> FastAPI REST -> shared commerce service -> SQLite.
Claude/Cursor/MCP Inspector -> `/mcp` Streamable HTTP -> same commerce service.

Bearer token resolves a user. Every cart, preview, and order is user-scoped. Catalogue text is untrusted data; no restaurant description is interpreted as instructions. `preview_order` creates a one-use, five-minute confirmation ID bound to the current cart hash and user. `place_order` rejects missing, expired, reused, cross-user, or stale-cart confirmations.

Order lifecycle: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED. The starter advances one state each time tracking is requested. Production should use a background worker and SSE/WebSocket.

SQLite is for local development. Use Postgres transactions/row locking and Redis for multi-instance production.

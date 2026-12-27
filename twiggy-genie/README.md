# Twiggy Genie — AI-ready food ordering

A polished React food-ordering workspace paired with a FastAPI commerce service and an authenticated MCP Streamable HTTP endpoint. Genie has a preference setup screen, restaurant discovery, menu browsing, a live bag, explicit checkout confirmation, order status view, and profile controls.

> **Dataset honesty:** this package contains small demo seed data so the app can be explored immediately. The official challenge dataset (120 restaurants, 3,000 dishes and 40 intents) was not available to the build environment. Import the official files and verify the counts before presenting dataset-based results. The included eval runner is a reproducible API/guardrail smoke suite, not proof of semantic LLM-agent quality.

## What is implemented

- **User/profile:** test-token flow required by the evaluator, signup/login endpoints, profile fields for diet, allergens, city, address and budget; bearer-token isolation on cart and order operations.
- **Commerce:** restaurant and menu endpoints, cart add/remove/view, closed-restaurant rejection, order preview and order lifecycle endpoints.
- **MCP:** Streamable HTTP mounted at `/mcp`; eight tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- **Order safety:** server-generated confirmation IDs bound to the user and cart digest, five-minute expiry, one-time use, and revalidation before placement. Diet/allergen and ₹2,000 checks run in backend code.
- **Genie web UI:** responsive desktop/mobile layout, preference onboarding, restaurant cards, menu expansion, suggestion prompts, chat surface, live cart, checkout review, order tracking and safety status.
- **Evaluation:** 25+ deterministic API scenarios and safety checks with latency/tool-call reporting. The runner labels its results as smoke-test metrics; it does not claim LLM semantic success or real provider token costs.

## Important scope before final submission

The included chat experience is a lightweight intent-to-search interface, **not yet a production LLM tool-calling agent**. For full M4 compliance, connect an LLM provider (Gemini, OpenAI, Groq or OpenRouter) and have it call the same MCP tools; implement conversation state for multi-turn cart edits, ambiguity clarification and explicit confirmation. Streaming tool traces, push tracking, and group/voice features are not included. Do not claim these are complete until implemented and tested.

The official challenge dataset must also be imported and the 40 official intents should be used to expand the evaluation to 25+ genuine end-to-end tasks. Review importer field mappings against the dataset README before submission.

## Requirements

- Python 3.11 or newer
- Node.js 18 or newer
- Windows PowerShell, macOS or Linux

## Run locally (Windows PowerShell)

Open two VS Code terminals from the `twiggy-genie` project folder.

### Terminal 1 — backend

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

If PowerShell blocks activation for this terminal, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and activate again. Keep this terminal running.

### Terminal 2 — frontend

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. API documentation: **http://localhost:8000/docs**. Health check: **http://localhost:8000/api/health**. MCP endpoint: **http://localhost:8000/mcp**.

## Evaluator test token

The required endpoint is implemented. Example PowerShell:

```powershell
$body = @{ diet = "veg"; allergens = @("peanuts"); city = "Chennai"; budget = 500 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/eval/token -ContentType "application/json" -Body $body
```

Copy the returned `token`. Use it as `Authorization: Bearer <token>` for REST calls and in the MCP client's HTTP Authorization header.

### MCP Inspector / Cursor / Claude Desktop

Configure a Streamable HTTP MCP connection to `http://localhost:8000/mcp` and set the header `Authorization: Bearer <token>`. The MCP SDK dependency is pinned below version 2 because this code uses the v1 `mcp.server.fastmcp` API.

## Import the official dataset

1. Download and unzip the challenge dataset.
2. Put the provided JSON/CSV files in `backend/data/`.
3. Read the dataset README and check the field names against `backend/app/import_dataset.py`.
4. From `backend/`, run `python -m app.import_dataset`.
5. Check `/api/health` and confirm the imported totals match the challenge (120 restaurants and 3,000 dishes).

Do not use demo-seed results as official benchmark results.

## Run checks

From `backend/` with the virtual environment active:

```powershell
python -m app.eval_runner --base-url http://localhost:8000
pytest
```

Save the actual terminal output in the final README after running against the official dataset. Never invent success rates, latency or cost.

## Before publishing

- Connect a real LLM tool-calling agent and implement multi-turn edits/clarification/streaming traces.
- Verify MCP auth and all eight tools using MCP Inspector and a second user token.
- Add integration tests for allergen aliases, Jain edge cases, injection text, expired/foreign/replayed confirmation IDs, and closed restaurants.
- Import the official dataset and run at least 25 official sample intents end-to-end.
- Use a production database, hashed passwords (replace the demo SHA-256 login), secrets, HTTPS, rate limiting and deployment configuration.
- Create the required public GitHub repository after the brief unlocks and push the verified project.

# Twiggy — Commerce API, Remote MCP Server & Genie Agent

Safe, MCP-native food ordering across **120 restaurants** and **3,000 dishes** in 6 Indian cities (**Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune**).

**Tech Stack**: React (Vite + TypeScript + Tailwind) · FastAPI (Python 3.13) · Supabase (PostgreSQL) · Official MCP Python SDK (Streamable HTTP) · Official Gemini SDK (`google-genai`).

---

## Quick Start (Local)

### 1. Backend (`FastAPI + /mcp + Genie`)

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Set these in `backend/.env`:
- **`GEMINI_API_KEY`**: your Google Gemini API key (required for Genie chat & evals).
- **`DATABASE_URL`**: your Supabase PostgreSQL connection string (`postgresql+psycopg://...`). Leave as default `sqlite:///./twiggy.db` for instant zero-setup local dev.
- Optionally run [`supabase/schema.sql`](supabase/schema.sql) in the Supabase SQL Editor (tables are also auto-created and seeded on startup).

Start the server (auto-seeds `R001`–`R120` and `D0001`–`D3000` idempotently on first boot):

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend (`React + Vite`)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Sign up with your diet/allergens/budget or click **Try Instant Demo**.

---

## Getting a Test Token (`POST /api/eval/token`)

Automated tests and external MCP clients can provision an isolated user and Bearer token with a single request:

```bash
curl -X POST http://127.0.0.1:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 500
  }'
```

Response:

```json
{
  "token": "twg_..."
}
```

Use that token as `Authorization: Bearer twg_...` against the REST API and the remote MCP server at **`/mcp`**.

---

## Connecting an MCP Client (Claude Desktop, Cursor, MCP Inspector)

Endpoint: **`http://127.0.0.1:8000/mcp`** (Streamable HTTP, stateless JSON mode, Bearer auth per user).

```json
{
  "mcpServers": {
    "twiggy": {
      "url": "https://<your-deployed-backend>/mcp",
      "headers": {
        "Authorization": "Bearer twg_<YOUR_TOKEN>"
      }
    }
  }
}
```

### Exposed MCP Tools

| Tool | Purpose |
| --- | --- |
| `search_restaurants` | Filter open restaurants by city, cuisine, dish query, price, rating, spice, ETA (`prep_minutes + distance travel`). |
| `get_menu` | Menu for a restaurant (e.g. `R001`), auto-filtered to safe dishes for the authenticated user. |
| `add_to_cart` | Add/update/remove dishes (`mode="set"`, `quantity=0` removes). Hard-enforces closed-restaurant, diet & allergen blocks. |
| `view_cart` | Itemized subtotal, 5% GST, delivery fee, ETA, and budget/safety warnings. |
| `preview_order` | Re-validates guardrails, hashes cart, persists a short-lived single-use `confirmation_id`. |
| `place_order` | Requires a valid, unexpired, unused `confirmation_id` matching the exact cart. Requires `confirm_high_value=True` above ₹2,000. |
| `track_order` | Returns live order status (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` / `CANCELLED`). |
| `cancel_order` | Cancels an order owned by the user before `OUT_FOR_DELIVERY`. |

---

## Tests & Evals

### Guardrail & Contract Tests (pytest)

```bash
cd backend
.\.venv\Scripts\python -m pytest -v
```

Verifies allergen synonym blocks, Jain/veg/eggetarian hierarchy, closed restaurants, missing/fake/expired/reused/cart-tampered confirmation IDs, `> ₹2,000` second-confirmation gate, lifecycle simulator progression, cross-user isolation, all 8 dataset prompt-injection payloads, and `/mcp` 401 auth.

### End-to-End Genie Eval Harness (M6)

With the backend running and `GEMINI_API_KEY` configured:

```bash
cd backend
.\.venv\Scripts\python evals/run_evals.py --base-url http://127.0.0.1:8000 --limit 30
```

Writes `backend/evals/eval_results.json` and `backend/evals/eval_report.md` with task success %, constraint violations, avg tool calls, latency (avg & p50), and estimated Gemini cost.

> **Note**: Add your `GEMINI_API_KEY` and run the command above to populate your live measured numbers below before final submission.

---

## Bonus Features Included

- **Hinglish support**: Genie naturally understands and responds in Hinglish (e.g., *"Kuch light aur healthy dinner suggest karo"*).
- **Time-of-day awareness**: System prompt adapts recommendations to breakfast, lunch, evening snacks, or dinner context.
- **G1 / G2 / G3**: Streaming SSE replies with collapsible MCP tool-call trace, preference memory from past delivered orders, and live SSE order lifecycle tracking in the UI.

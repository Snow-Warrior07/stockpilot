# StockPilot — Inventory Management for Dark Stores

A small, beginner-friendly inventory system modelled on how a quick-commerce
business tracks stock across many dark stores. You can read the whole thing in
an afternoon, and it's built so it can grow into a production system.

- **Track** products (SKUs) and stock levels in every store
- **Record** receiving, sales, transfers, and adjustments. Every change is logged.
- **Alert** when an item falls to its reorder level, before it runs out
- **See** stock, inventory value, and recent activity on a live dashboard
- **Integrate** through a versioned REST API with auto-generated docs at `/docs`

> Product thinking (problem, users, metrics, roadmap) is in [docs/PRODUCT.md](docs/PRODUCT.md).

---

## Run it in 4 steps

You need **Python 3.10+**. From this folder:

```bash
# 1. Create an isolated Python environment
python -m venv .venv

# 2. Activate it
#    Windows:      .venv\Scripts\activate
#    Mac / Linux:  source .venv/bin/activate

# 3. Install dependencies and load demo data
pip install -r requirements.txt
python -m app.seed

# 4. Start the server
uvicorn app.main:app --reload
```

Then open:

| URL | What you get |
|---|---|
| http://127.0.0.1:8000 | Dashboard |
| http://127.0.0.1:8000/docs | Interactive API docs (try every endpoint in the browser) |

Run the tests with `pytest`.

---

## How it works (in plain English)

There are just **4 tables**:

| Table | Think of it as | Example |
|---|---|---|
| `stores` | A place that holds stock | "Koramangala Dark Store" |
| `products` | Something we sell | `MILK-500`, Toned Milk 500ml, ₹27, reorder at 40 |
| `stock` | How many of product X are in store Y right now | Koramangala has 12 × MILK-500 |
| `stock_movements` | Every change, forever | "SALE −3, Koramangala, MILK-500, left 12" |

**The golden rule:** stock numbers are never edited directly. Every change is a
*movement* (RECEIVE, SALE, TRANSFER_IN/OUT, ADJUSTMENT) that updates the count
**and** writes a log entry in the same database transaction. So you can always
answer *"why do we have 12 milk packets?"* That's how real warehouse and
accounting systems work.

### Rules the system enforces

1. **Stock can't go negative.** The app checks it, and a database constraint backs it up.
2. **No overselling.** The stock row is locked while it's updated, so two orders can't take the last unit at once.
3. **Transfers are all-or-nothing.** If the destination step fails, the source isn't debited.
4. **Adjustments need a reason** (damaged, expired, audit correction), because shrinkage is a key metric.
5. **SKUs are unique.**

---

## Project structure

```
inventory-system/
├── app/
│   ├── main.py          ← starts the app, wires everything together
│   ├── database.py      ← DB connection (SQLite now, Postgres later)
│   ├── models.py        ← the 4 tables
│   ├── schemas.py       ← what the API accepts/returns (with validation)
│   ├── services.py      ← ALL business rules live here
│   ├── routers/
│   │   ├── catalog.py   ← /stores, /products
│   │   └── inventory.py ← /inventory: receive, sell, adjust, transfer, reports
│   └── seed.py          ← demo data
├── static/              ← dashboard (plain HTML/CSS/JS, no build step)
├── tests/               ← automated tests
└── docs/PRODUCT.md      ← product requirements & roadmap
```

**Why this layering?** `routers → services → models` keeps each file doing one
job. The routes only handle HTTP; the rules in `services.py` can be reused
unchanged by a mobile app, a background job, or a message-queue consumer.

---

## API cheat sheet

All endpoints are under `/api/v1`.

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/stores` | List / create stores |
| GET/POST | `/products?search=&category=&limit=&offset=` | List (paginated) / create products |
| GET/PATCH | `/products/{id}` | View / update a product |
| GET | `/inventory?store_id=&low_only=true` | Stock levels, optionally low-stock only |
| GET | `/inventory/summary` | KPI numbers for the dashboard |
| POST | `/inventory/receive` | Supplier delivery (+) |
| POST | `/inventory/sell` | Customer order (−), fails if not enough stock |
| POST | `/inventory/adjust` | Correction / write-off (±, reason required) |
| POST | `/inventory/transfer` | Store → store, atomic |
| GET | `/inventory/movements` | Audit trail, newest first |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/inventory/sell \
  -H "Content-Type: application/json" \
  -d '{"store_id": 1, "product_id": 1, "quantity": 2, "note": "Order #1042"}'
```

---

## Scaling up: what changes and what doesn't

The code was written so that scaling is mostly configuration, not a rewrite.

| Stage | Change | Already prepared by |
|---|---|---|
| **Demo** (now) | SQLite file | — |
| **1 city, real traffic** | Set `DATABASE_URL` to PostgreSQL; run several `uvicorn` workers behind a load balancer | `database.py` reads the env var; row locks (`with_for_update`) take effect on Postgres; app is stateless; `/health` endpoint |
| **Schema changes** | Add **Alembic** migrations instead of `create_all` | All tables defined in `models.py` |
| **Many cities, 1000s of SKUs** | Add caching (Redis) for read-heavy stock views; read replicas | Pagination on lists; aggregates computed in SQL, not Python |
| **Event-driven** | Publish each `StockMovement` to Kafka for analytics, demand forecasting, auto-reorder | Every change already flows through one function (`_apply_movement`) |
| **Security** | Add auth (JWT) + roles (store manager vs. admin) as a FastAPI dependency | Routes use dependency injection |
| **Breaking API changes** | Ship `/api/v2` alongside `/api/v1` | Versioned prefix |

## Tech stack

- **FastAPI**: a modern Python web framework; generates API docs automatically
- **SQLAlchemy 2.0**: talks to the database; the same code works with SQLite and PostgreSQL
- **Pydantic**: validates every request
- **pytest**: tests
- **Vanilla JS dashboard**: no React or build tools, so there's less to learn

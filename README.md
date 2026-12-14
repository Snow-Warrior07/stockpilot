# StockPilot: Inventory Management for Dark Stores

I built StockPilot to understand how a quick-commerce company keeps track of
stock across dozens of small dark stores, where running out of milk at 8am
means losing an order and often the customer.

It's deliberately small. You can read all of it in an afternoon, even if you're
new to backend code. But I made the decisions a real system would need, so it
can grow without a rewrite.

What it does:

- Keeps a stock count for every product in every store
- Records deliveries, sales, transfers between stores, and corrections, and logs every one of them
- Flags items that have dropped to their reorder level, before they run out
- Shows it all on a simple dashboard, plus an API with docs you can try in the browser

If you're more interested in the product side (who it's for, what to measure,
what comes next), see [docs/PRODUCT.md](docs/PRODUCT.md).

---

## Getting it running

You'll need Python 3.10 or newer. From this folder:

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate
# Mac / Linux
source .venv/bin/activate

pip install -r requirements.txt
python -m app.seed               # loads 3 demo stores and 14 products
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 for the dashboard, or http://127.0.0.1:8000/docs to
play with the API. Run `pytest` to run the tests.

---

## A look at the demo data

The seed script stocks three dark stores with 14 everyday products, then
simulates a day of orders. These are the numbers you'll see on the dashboard
after running it.

| Metric | Value |
|---|---|
| Stores | 3 |
| Products | 14 |
| Units on the shelves | 1,369 |
| Inventory value | ₹82,943 |
| Items that need reordering | 14 of 42 |
| Out of stock | 0 |

**Inventory value by store (₹)**

```mermaid
xychart-beta
    x-axis ["Gurugram Sec 29", "HSR Layout", "Koramangala"]
    y-axis "Value (₹)" 0 --> 35000
    bar [30990, 28185, 23768]
```

**Items needing a reorder, by store.** Koramangala sold through the most stock,
so half of its items are already at or below their reorder level.

```mermaid
xychart-beta
    x-axis ["Gurugram Sec 29", "HSR Layout", "Koramangala"]
    y-axis "Items at reorder level" 0 --> 14
    bar [4, 3, 7]
```

**Stock health across all 42 store and product pairs**

```mermaid
pie showData
    "Healthy" : 28
    "Needs reorder" : 14
    "Out of stock" : 0
```

**Where the money sits, by category (₹).** Staples are a small share of units
but the biggest share of value, because a 5kg bag of rice costs far more than a
packet of chips.

```mermaid
pie showData
    "Staples" : 25740
    "Dairy" : 17727
    "Fruits & Vegetables" : 15645
    "Eggs & Meat" : 8760
    "Bakery" : 6200
    "Beverages" : 3520
    "Snacks" : 2000
    "Frozen" : 1791
    "Household" : 1560
```

**Stock in vs. stock out.** 2,191 units came in from suppliers and 822 went out
to customers.

```mermaid
xychart-beta
    x-axis ["Received", "Sold"]
    y-axis "Units" 0 --> 2500
    bar [2191, 822]
```

---

## How it works

### The data

There are only four tables.

```mermaid
erDiagram
    STORES ||--o{ STOCK : holds
    PRODUCTS ||--o{ STOCK : "is stocked as"
    STORES ||--o{ STOCK_MOVEMENTS : records
    PRODUCTS ||--o{ STOCK_MOVEMENTS : records

    STORES {
        int id
        string name "Koramangala Dark Store"
        string city
    }
    PRODUCTS {
        int id
        string sku "MILK-500, unique"
        string name
        string category
        float price
        int reorder_level "alert at or below this"
    }
    STOCK {
        int store_id
        int product_id
        int quantity "never below 0"
    }
    STOCK_MOVEMENTS {
        int id
        string type "RECEIVE, SALE, TRANSFER, ADJUSTMENT"
        int quantity_change "+ or -"
        int quantity_after
        string note
        datetime created_at
    }
```

- **stores**: the places that hold stock
- **products**: what we sell, each with a unique SKU and its own reorder level
- **stock**: how many of a product are in a store right now
- **stock_movements**: a log of every change, ever

The most important decision in the project is that nothing edits the stock
count directly. Every change is a movement that updates the count and writes a
log entry in the same database transaction. If the dashboard says there are 12
packets of milk, you can always trace exactly how it got there. Warehouses and
accountants have worked this way for a long time, and for good reason.

### What happens when an order comes in

```mermaid
sequenceDiagram
    actor Picker
    participant API as API (routers)
    participant Logic as Business rules (services.py)
    participant DB as Database

    Picker->>API: POST /inventory/sell (2 x Milk)
    API->>Logic: sell_stock()
    Logic->>DB: Lock this store's milk row
    DB-->>Logic: quantity = 12
    alt enough stock
        Logic->>DB: quantity = 10, add SALE movement
        Logic->>DB: COMMIT
        API-->>Picker: 201 Created
    else not enough
        Logic-->>API: InventoryError
        API-->>Picker: 400 "Not enough stock: have 1, tried to remove 2"
    end
```

The lock matters. Without it, two pickers could both see "1 left" and both sell it.

### Rules it enforces

1. Stock never goes negative. The code checks, and the database has a constraint as a backup.
2. No overselling, thanks to the row lock above.
3. Transfers happen fully or not at all. If the second store's update fails, the first store isn't charged.
4. Corrections need a reason, like "damaged" or "expired". Unexplained write-offs are where money quietly disappears.
5. Every SKU is unique.

### How the code is organised

```mermaid
flowchart LR
    UI["Dashboard<br/>static/"] --> R
    EXT["Other apps<br/>(order system, supplier portal)"] --> R
    R["Routers<br/>handle HTTP only"] --> S["services.py<br/>all business rules"]
    S --> M["models.py<br/>tables"]
    M --> DB[("SQLite today<br/>PostgreSQL later")]
```

```
inventory-system/
├── app/
│   ├── main.py          starts the app and wires everything up
│   ├── database.py      database connection
│   ├── models.py        the four tables
│   ├── schemas.py       what the API accepts and returns, with validation
│   ├── services.py      every business rule lives here
│   ├── routers/
│   │   ├── catalog.py   /stores and /products
│   │   └── inventory.py receive, sell, adjust, transfer, reports
│   └── seed.py          demo data
├── static/              the dashboard (plain HTML, CSS and JS)
├── tests/
└── docs/PRODUCT.md
```

Routes only translate web requests into Python calls. The actual rules sit in
`services.py`, so a mobile app or a background job could reuse them as they are.

---

## API at a glance

Everything lives under `/api/v1`.

| Method | Path | What it does |
|---|---|---|
| GET, POST | `/stores` | List or add stores |
| GET, POST | `/products?search=&category=&limit=&offset=` | List (paged) or add products |
| GET, PATCH | `/products/{id}` | View or edit a product |
| GET | `/inventory?store_id=&low_only=true` | Stock levels, optionally just the low ones |
| GET | `/inventory/summary` | The numbers at the top of the dashboard |
| POST | `/inventory/receive` | A supplier delivery arrived |
| POST | `/inventory/sell` | A customer order was picked (fails if there isn't enough) |
| POST | `/inventory/adjust` | Fix a count or write something off (reason required) |
| POST | `/inventory/transfer` | Move stock between stores |
| GET | `/inventory/movements` | The full history, newest first |

For example, selling two units:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/inventory/sell \
  -H "Content-Type: application/json" \
  -d '{"store_id": 1, "product_id": 1, "quantity": 2, "note": "Order #1042"}'
```

---

## Growing it

Most of the work to scale this is configuration rather than rewriting, because
of a few choices made early on.

```mermaid
flowchart LR
    A["Today<br/>SQLite, one server"] --> B["One city<br/>PostgreSQL, several servers"]
    B --> C["Many cities<br/>Redis cache, read replicas"]
    C --> D["Event driven<br/>Kafka feeds forecasting and auto-reorder"]
```

| Step | What changes | What already makes it easy |
|---|---|---|
| One city with real traffic | Point `DATABASE_URL` at PostgreSQL and run several servers behind a load balancer | The database URL comes from config, row locks start working on Postgres, the app holds no state, and there's a `/health` check |
| Changing the schema safely | Use Alembic migrations instead of creating tables on startup | All tables are defined in one place |
| Many cities, thousands of SKUs | Cache the busiest reads in Redis and add read replicas | Lists are paged, and totals are calculated in the database |
| Real-time analytics | Send each stock movement to Kafka | Every change already goes through a single function, `_apply_movement` |
| Logins and roles | Add JWT auth as a FastAPI dependency | Routes already use dependency injection |
| Breaking API changes | Launch `/api/v2` next to `/api/v1` | The API is versioned from day one |

## Built with

- **FastAPI** for the web API, which also writes the `/docs` page for you
- **SQLAlchemy 2.0** for the database, so the same code runs on SQLite and PostgreSQL
- **Pydantic** to check every request before it touches the data
- **pytest** for tests
- Plain JavaScript for the dashboard, with no framework or build step to learn

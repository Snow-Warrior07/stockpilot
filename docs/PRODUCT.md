# StockPilot: Product Requirements Document

*Author: Abhitesh · Status: v1 shipped, v2 planned*

## 1. Problem

In 10-minute delivery, **an out-of-stock item is a lost order**, and often a
lost customer, because they just open another app. Dark stores are small, carry
2,000–6,000 SKUs, and many of those turn over within hours (milk, bread,
produce). Too much stock spoils; too little causes stockouts.

Three pain points:

1. **Stock numbers drift from reality.** Shelves get miscounted, damaged goods aren't logged, and nobody can explain why the system shows 12 when the shelf has 7.
2. **Reordering is reactive.** Managers find out an item is out when a picker can't find it.
3. **Stock is stuck in the wrong place.** One store has 80 units of a product while the store 3 km away has none.

## 2. Users & jobs-to-be-done

| User | Job to be done | v1 feature |
|---|---|---|
| **Store manager** | "Tell me what to reorder before it runs out." | Low-stock alerts per store, reorder level per SKU |
| **Inbound associate** | "Log a supplier delivery in seconds." | Receive action |
| **Picker / order system** | "Never promise an item we don't have." | Sell action that refuses to oversell |
| **City ops lead** | "Move surplus to stores that need it." | Atomic store-to-store transfers |
| **Finance / audit** | "Explain every unit and every write-off." | Movement ledger; reasons required on adjustments |

## 3. Success metrics

**North star: in-stock rate.** The share of (store, SKU) pairs available when a customer looks.

| Metric | Why it matters | How v1 enables it |
|---|---|---|
| In-stock rate / stockout count | Directly drives conversion & GMV | `out_of_stock_count`, `low_stock_count` |
| Shrinkage % (write-offs ÷ units received) | Wastage on perishables eats margin | Every ADJUSTMENT is logged with a reason |
| Inventory value per store | Working capital tied up | `inventory_value` KPI |
| Inventory accuracy (system vs. physical count) | Trust in the data | Ledger + `quantity_after` on each movement |

**Guardrail:** we shouldn't raise the in-stock rate by overstocking, so watch days-of-inventory and spoilage alongside it.

## 4. Scope

**In v1 (built):** multi-store stock, SKU catalog, receive/sell/adjust/transfer,
oversell protection, low-stock alerts, audit trail, KPI dashboard, REST API.

**Not in v1 (on purpose):** auth and roles, purchase orders, batch/expiry
tracking, forecasting. These came after the basic stock count and ledger were
reliable, because none of them work on stock numbers people don't trust.

## 5. Key product decisions

| Decision | Alternative considered | Why |
|---|---|---|
| Ledger of movements; never edit quantity directly | Simple "set quantity" field | Without the ledger you can't explain the numbers or measure shrinkage |
| Reorder level set **per SKU** | One global threshold | Milk (sells 100/day) and detergent (5/day) need very different buffers |
| Reason required on adjustments | Optional notes | Unexplained write-offs are where shrinkage hides |
| API-first, dashboard second | UI-only tool | The order system, supplier portals, and analytics all need the same data |

## 6. Roadmap

| Phase | Feature | Impact hypothesis |
|---|---|---|
| **v1.1** | Auth and roles (manager, associate, admin) | Needed before a real pilot |
| **v1.2** | Batch and **expiry tracking**, with first-expiry-first-out picking | Cut perishable wastage by about 20% |
| **v2** | **Auto-reorder**: dynamic reorder points from sales velocity × supplier lead time | Fewer stockouts without growing inventory |
| **v2** | Transfer suggestions ("Store A has 40 days of cover, Store B has 0.5") | Rebalance stock across a city |
| **v3** | Demand forecasting using weather, festivals, and day of week | Plan ahead for spikes like Diwali or rain-driven demand |
| **v3** | Stream movements to Kafka for real-time analytics | Live city-level inventory health view |

## 7. Risks & open questions

- **Count accuracy depends on discipline.** Mitigation: scheduled cycle counts on fast movers, and barcode scanning instead of manual entry.
- **Concurrency at peak load.** Row-level locking on Postgres handles it at moderate scale; at very high scale, consider reserving stock when an order is placed and confirming it at pick time.
- **Open:** should stock be *reserved* when an item enters the cart, or only at checkout? This is a trade-off between overselling risk and stock that looks unavailable but isn't.

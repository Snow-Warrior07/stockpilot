# StockPilot: Product Requirements

*Abhitesh · v1 built, v2 planned*

## The problem

In 10-minute delivery, an item that's out of stock is a lost order. Often it's
a lost customer too, because switching to another app takes a few seconds.

Dark stores are small and carry somewhere between 2,000 and 6,000 SKUs. A lot
of them (milk, bread, vegetables) sell through in hours. Order too much and it
spoils. Order too little and you run out. I kept coming back to three problems:

1. **The system and the shelf disagree.** Someone miscounts, damaged packs never get logged, and eventually the system says 12 when there are 7 on the shelf. Nobody can say why.
2. **Reordering happens too late.** A manager usually finds out something is gone when a picker can't find it.
3. **Stock ends up in the wrong place.** One store is sitting on 80 units while a store 3 km away has none.

## Who it's for

| Person | What they need | What v1 gives them |
|---|---|---|
| Store manager | To know what to reorder before it runs out | Low-stock alerts, with a reorder level set for each product |
| Inbound associate | To log a delivery quickly | A one-step "receive" action |
| Picker, or the order system | To never promise something that isn't there | Sales that refuse to go below zero |
| City ops lead | To move extra stock where it's needed | Transfers between stores that can't half-fail |
| Finance and audit | To account for every unit and every write-off | A full history, with a reason on every correction |

## How we'd know it's working

The main metric is **in-stock rate**: how often a product is actually available
when a customer looks for it in their nearest store.

| Metric | Why I care | Where v1 helps |
|---|---|---|
| In-stock rate and stockouts | Directly affects orders and revenue | Low-stock and out-of-stock counts on the dashboard |
| Shrinkage (write-offs as a share of units received) | Wasted perishables eat into thin margins | Every correction is logged with a reason |
| Inventory value per store | Money tied up on shelves | Inventory value on the dashboard |
| Inventory accuracy | If people don't trust the numbers, they stop using them | The movement history, with the stock level after each change |

There's an easy way to cheat the main metric: stock everything heavily. So I'd
also watch days of inventory on hand and spoilage. In-stock rate should go up
without those getting worse.

## What's in v1, and what isn't

**In:** stock across multiple stores, a product catalogue, receiving, selling,
corrections, transfers, protection against overselling, low-stock alerts, a
full history of changes, a dashboard and a REST API.

**Left out on purpose:** logins and roles, purchase orders, expiry tracking and
forecasting. All of them depend on stock numbers people can trust, so I wanted
to get that right first.

## Decisions I made, and why

| I chose | Instead of | Because |
|---|---|---|
| Logging every change and never editing the count directly | A simple editable quantity field | Without a history you can't explain the numbers or measure shrinkage |
| A reorder level for each product | One threshold for everything | Milk might sell 100 a day and detergent 5. They need very different buffers |
| Making a reason mandatory on corrections | Optional notes | Unexplained write-offs are exactly where shrinkage hides |
| Building the API first, then the dashboard | A dashboard-only tool | The order system, supplier portals and analytics all need the same data |

## What's next

| When | Feature | What I expect it to do |
|---|---|---|
| v1.1 | Logins and roles (manager, associate, admin) | Needed before any real pilot |
| v1.2 | Batch and expiry tracking, picking the soonest-expiring stock first | Cut perishable waste by around 20% |
| v2 | Automatic reorder points based on how fast things sell and how long suppliers take | Fewer stockouts without carrying more stock |
| v2 | Transfer suggestions, like "Store A has 40 days of cover, Store B has half a day" | Balance stock across a city |
| v3 | Demand forecasting using weather, festivals and day of the week | Be ready for Diwali, or the rush when it starts raining |
| v3 | Streaming every stock change to Kafka | A live view of inventory health across a city |

## Risks and open questions

- **The counts are only as good as the people doing them.** Regular spot counts on fast movers, and barcode scanning instead of typing, would help a lot.
- **Lots of orders at once.** Row locks on PostgreSQL handle a moderate load. At very high volume it may be better to reserve stock when an order is placed and confirm it at pick time.
- **Still open:** should we hold stock as soon as someone adds it to their cart, or only at checkout? Holding it early avoids overselling, but items sitting in abandoned carts can look sold out to everyone else.

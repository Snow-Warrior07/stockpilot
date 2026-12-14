// Tiny dashboard: plain JavaScript, no framework, no build step.
// Every piece of data comes from the same API you can explore at /docs.

const API = "/api/v1";
const $ = (id) => document.getElementById(id);
let stores = [], products = [];

async function api(path, options = {}) {
  const res = await fetch(API + path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await res.json();
  if (!res.ok) {
    // FastAPI validation errors come back as a list; business errors as a string.
    const d = body.detail;
    throw new Error(Array.isArray(d) ? d.map((e) => `${e.loc.at(-1)}: ${e.msg}`).join(", ") : d);
  }
  return body;
}

const inr = (n) => "₹" + Number(n).toLocaleString("en-IN", { maximumFractionDigits: 0 });
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

async function loadSummary() {
  const s = await api("/inventory/summary");
  const cards = [
    ["Stores", s.total_stores],
    ["Products (SKUs)", s.total_products],
    ["Units in stock", s.total_units.toLocaleString("en-IN")],
    ["Inventory value", inr(s.inventory_value)],
    ["Low stock", s.low_stock_count, s.low_stock_count > 0],
    ["Out of stock", s.out_of_stock_count, s.out_of_stock_count > 0],
  ];
  $("kpis").innerHTML = cards
    .map(([label, value, alert]) => `<div class="kpi ${alert ? "alert" : ""}"><div class="label">${label}</div><div class="value">${value}</div></div>`)
    .join("");
}

async function loadStock() {
  const params = new URLSearchParams();
  if ($("filter-store").value) params.set("store_id", $("filter-store").value);
  if ($("low-only").checked) params.set("low_only", "true");
  const rows = await api("/inventory?" + params);
  $("stock-body").innerHTML = rows.length
    ? rows.map((r) => {
        const status = r.quantity === 0 ? ["out", "Out of stock"] : r.is_low ? ["low", "Reorder"] : ["ok", "Healthy"];
        return `<tr><td>${esc(r.store_name)}</td><td>${esc(r.sku)}</td><td>${esc(r.product_name)}</td><td>${esc(r.category)}</td>
          <td class="num">${r.quantity}</td><td class="num">${r.reorder_level}</td>
          <td><span class="pill ${status[0]}">${status[1]}</span></td></tr>`;
      }).join("")
    : `<tr><td colspan="7">No stock yet. Run <code>python -m app.seed</code> or receive some stock above.</td></tr>`;
}

async function loadMovements() {
  const moves = await api("/inventory/movements?limit=15");
  const storeName = Object.fromEntries(stores.map((s) => [s.id, s.name]));
  const productName = Object.fromEntries(products.map((p) => [p.id, p.name]));
  $("moves-body").innerHTML = moves.map((m) => `<tr>
      <td>${new Date(m.created_at + (m.created_at.endsWith("Z") || m.created_at.includes("+") ? "" : "Z")).toLocaleString()}</td>
      <td>${m.type}</td><td>${esc(storeName[m.store_id])}</td><td>${esc(productName[m.product_id])}</td>
      <td class="num ${m.quantity_change > 0 ? "pos" : "neg"}">${m.quantity_change > 0 ? "+" : ""}${m.quantity_change}</td>
      <td class="num">${m.quantity_after}</td><td>${esc(m.note)}</td></tr>`).join("");
}

async function loadCatalog() {
  [stores, products] = await Promise.all([api("/stores"), api("/products?limit=500")]);
  const storeOpts = stores.map((s) => `<option value="${s.id}">${esc(s.name)}</option>`).join("");
  $("store").innerHTML = storeOpts;
  $("to-store").innerHTML = storeOpts;
  $("filter-store").innerHTML = `<option value="">All stores</option>` + storeOpts;
  $("product").innerHTML = products.map((p) => `<option value="${p.id}">${esc(p.name)} (${esc(p.sku)})</option>`).join("");
}

const refresh = () => Promise.all([loadSummary(), loadStock(), loadMovements()]);

$("action").addEventListener("change", () => {
  $("to-store-wrap").hidden = $("action").value !== "transfer";
});
$("filter-store").addEventListener("change", loadStock);
$("low-only").addEventListener("change", loadStock);

$("action-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const action = $("action").value;
  const qty = Number($("qty").value);
  const note = $("note").value || null;
  const base = { store_id: +$("store").value, product_id: +$("product").value };
  const payloads = {
    receive: { ...base, quantity: qty, note },
    sell: { ...base, quantity: qty, note },
    adjust: { ...base, quantity_change: qty, note },
    transfer: { from_store_id: base.store_id, to_store_id: +$("to-store").value, product_id: base.product_id, quantity: qty, note },
  };
  try {
    await api(`/inventory/${action}`, { method: "POST", body: JSON.stringify(payloads[action]) });
    $("msg").className = "ok";
    $("msg").textContent = "Saved ✔";
    await refresh();
  } catch (err) {
    $("msg").className = "err";
    $("msg").textContent = err.message;
  }
});

loadCatalog().then(refresh).catch((err) => {
  $("msg").className = "err";
  $("msg").textContent = "Could not reach the API: " + err.message;
});

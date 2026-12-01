# A three-minute QueryLens interview demonstration

Use `examples/pilot-shop.csv`, a small **fictional** INR shop export with ten orders. Keep the original file and this answer key available. The free public service runs the trained classifier; Qwen generation runs locally. State the active mode when demonstrating it.

## Before the interview

1. Open the app ahead of time. A free host may need time to respond. Keep a local copy available using the main README's install/run instructions.
2. For a local Qwen demonstration, set the configured GGUF path if weights are outside the selected data directory, start the local server, and select the local-language-model mode. Loading weights for the first question adds cold-start time.
3. Use the supplied fictional CSV and INR. It has one row per order, ISO dates, stable customer IDs, explicit completed/cancelled states and refund amounts. Do not describe it as a real client's data.

## 0:00–0:50 — Start with the user's task

Explain: a shop owner has a spreadsheet and wants business answers without writing SQL.

Open **Your shop data**, select `pilot-shop.csv`, check column matches, choose INR and confirm status meanings, one order per row and the amount assumptions. Review the preview before importing. Expected checks: **INR 4,250 net revenue, 8 completed orders, INR 531.25 average order value, 9.57% refunded amount ratio**.

## 0:50–1:30 — Show an answer that can be inspected

Ask for total net revenue in classifier mode. Explain that this is a trained nine-intent classifier selecting an approved query, not unrestricted language-model SQL generation. Review the SQL and its business definitions, then execute it. It should return **4,250**. Cancelled orders contribute zero; refunds are deducted only for completed orders.

Show the difference between the user's short query and the expanded model SQL. Calculated fields are ordered by dependencies; the database executes the resulting query. SQLglot supplies parsing and DuckDB supplies execution/optimization.

## 1:30–2:10 — Show a useful filtered question locally

In local Qwen mode, ask: **What is the average net order value for completed Partner orders?**

Expected result is **INR 700.00**, from (600 + 800) / 2. Inspect a query using the Partner and completed filters before running it. If the model abstains or fails, show that outcome honestly and use the clearly labeled SQL editor to explain the correct calculation:

```sql
SELECT ROUND(AVG(net_revenue), 2)
FROM orders
WHERE channel = 'Partner' AND status = 'completed'
```

The public classifier supports nine unfiltered reports. Do not present manually entered SQL there as live Qwen generation.

## 2:10–2:35 — Explain a failure and a boundary

The historical Partner-average failure divided all-shop revenue by a Partner-only count. That query could run while giving the wrong answer. The new conservative check requires explicit question filters before aggregation and can trigger a single local repair. It does not prove every possible SQL query matches natural-language intent.

Ask for profit after product costs and taxes. The file does not contain those inputs; a refusal is appropriate. Show that the tool cannot infer information that the shop did not supply.

## 2:35–3:00 — Show measured evidence

Open **AI Lab** and distinguish the small historical synthetic experiment from the separate 210-case public-data evaluation. Use the checked-in report's current figures, including failures, latency and hardware. The new data consists of one real retail source and two fictional public sample databases; question templates are AI-assisted and independent human review is pending. Do not say the public host performs Qwen inference.

Explain one tradeoff you can defend: selective classification coverage, CPU response time, validation versus answer correctness, or temporary session workspaces. The volunteer usability kit is prepared, but no real-user/time-saving claims can be made until observations are collected.

## Suggested preparation

Be able to explain what you trained versus which pretrained model you integrated; why the classifier may abstain; why valid SQL may still give the wrong business answer; how the two evaluation implementations check reference answers; which data is excluded from training/retrieval; and which limits remain in the public demo. Practice a complete demo and keep a short recording as a fallback.

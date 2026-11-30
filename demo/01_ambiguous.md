# Ambiguous search, clarification, selection

Shows the clarification flow. 'cable gland pg16' matches two products with the same name (plain and brass), so search_products returns needs_clarification with five numbered choices. Look for the agent relaying the tool's question and choices without adding its own question, then resolving 'the brass one' to P-0018 from the choices and calling get_product_details with that id.

**User:** I need a cable gland pg16


**Agent:** I'll search for that for you.

- tool call `search_products` `{"query": "cable gland pg16"}`

<details><summary>tool result: search_products</summary>

```json
{
  "status": "needs_clarification",
  "query": "cable gland pg16",
  "question": "I found 5 products that could match 'cable gland pg16'. Which one did you mean?",
  "choices": [
    {
      "n": 1,
      "id": "P-0017",
      "name": "Cable Gland PG16",
      "code": "CBL-GLD-PG16",
      "price": 1.3,
      "currency": "MYR",
      "uom": "PCS",
      "detail": "Nylon cable gland"
    },
    {
      "n": 2,
      "id": "P-0018",
      "name": "Cable Gland PG16",
      "code": "CBL-GLD-PG16-BR",
      "price": 1.55,
      "currency": "MYR",
      "uom": "PCS",
      "detail": "Brass cable gland"
    },
    {
      "n": 3,
      "id": "P-0020",
      "name": "Cable Trunking 25 x 16mm",
      "code": "CBL-TRK-25X16",
      "price": 4.5,
      "currency": "MYR",
      "uom": "MTR"
    },
    {
      "n": 4,
      "id": "P-0021",
      "name": "Cable Lug 2.5mm",
      "code": "CBL-LUG-25",
      "price": 0.22,
      "currency": "MYR",
      "uom": "PCS"
    },
    {
      "n": 5,
      "id": "P-0022",
      "name": "Armoured Cable 6.0mm",
      "code": "CBL-ARM-60",
      "price": 9.4,
      "currency": "MYR",
      "uom": "MTR"
    }
  ]
}
```

</details>


**Agent:** I found 5 products that could match 'cable gland pg16'. Which one did you mean?

1. Cable Gland PG16 (CBL-GLD-PG16) — Nylon cable gland — MYR 1.30/PCS
2. Cable Gland PG16 (CBL-GLD-PG16-BR) — Brass cable gland — MYR 1.55/PCS
3. Cable Trunking 25 x 16mm (CBL-TRK-25X16) — MYR 4.50/MTR
4. Cable Lug 2.5mm (CBL-LUG-25) — MYR 0.22/PCS
5. Armoured Cable 6.0mm (CBL-ARM-60) — MYR 9.40/MTR

---

**User:** the brass one

- tool call `get_product_details` `{"product_id": "P-0018"}`

<details><summary>tool result: get_product_details</summary>

```json
{
  "status": "ok",
  "id": "P-0018",
  "name": "Cable Gland PG16",
  "code": "CBL-GLD-PG16-BR",
  "category": "Cables & Wiring",
  "price": 1.55,
  "currency": "MYR",
  "uom": "PCS",
  "stock": 350,
  "description": "Brass cable gland, PG16 thread, nickel plated, IP68."
}
```

</details>


**Agent:** Here's the brass one:

**Cable Gland PG16** (CBL-GLD-PG16-BR) — MYR 1.55/PCS
- Brass cable gland, PG16 thread, nickel plated, IP68
- Category: Cables & Wiring
- In stock: 350 PCS

Would you like me to add it to your shortlist? If so, how many pieces?

---

Final shortlist state: `[]`

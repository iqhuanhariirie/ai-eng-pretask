# Error cases

Shows tool errors turned into plain replies. Error cases shown: invalid_quantity (quantity 0) and product_not_found (P-9999). For 'add 2 of P-0004' the model looked up P-0004 via get_product_details, which marks the id as seen, so neither ShortlistGuardMiddleware nor not_from_search fired (guard behaviour is covered by tests/test_agent.py). 'flux capacitor' produced a low-score clarification (HRC Fuse 100A) rather than no_results: t_min was lowered to 0.20 in the eval task and this query sits on that edge. A direct search of the same query returned no_results; the difference is likely live query embeddings varying slightly between calls.

**User:** add 0 of FST-HB-M12X50

- tool call `search_products` `{"query": "FST-HB-M12X50"}`

<details><summary>tool result: search_products</summary>

```json
{
  "status": "selected",
  "query": "FST-HB-M12X50",
  "product": {
    "id": "P-0001",
    "name": "Hex Bolt M12 x 50mm",
    "code": "FST-HB-M12X50",
    "price": 1.85,
    "currency": "MYR",
    "uom": "PCS",
    "score": 1.335
  }
}
```

</details>

- tool call `add_to_shortlist` `{"items": [{"product_id": "P-0001", "quantity": 0}]}`

<details><summary>tool result: add_to_shortlist</summary>

```json
{
  "status": "error",
  "added": [],
  "rejected": [
    {
      "product_id": "P-0001",
      "error": "invalid_quantity",
      "message": "Quantity must be a whole number from 1 to 10,000."
    }
  ],
  "warnings": []
}
```

</details>


**Agent:** I found the product — Hex Bolt M12 x 50mm (FST-HB-M12X50) — but I couldn't add it: quantity must be a whole number from 1 to 10,000, so 0 isn't allowed. How many would you like?

---

**User:** show details for product P-9999

- tool call `get_product_details` `{"product_id": "P-9999"}`

<details><summary>tool result: get_product_details</summary>

```json
{
  "status": "error",
  "error": "product_not_found",
  "product_id": "P-9999",
  "message": "No product has id 'P-9999'.",
  "suggestion": "Use search_products to find the right id."
}
```

</details>


**Agent:** There's no product with id P-9999 in the catalog. If you tell me the name or code you're looking for, I can search for it.

---

**User:** add 2 of P-0004

- tool call `get_product_details` `{"product_id": "P-0004"}`

<details><summary>tool result: get_product_details</summary>

```json
{
  "status": "ok",
  "id": "P-0004",
  "name": "Hex Nut M12",
  "code": "FST-HN-M12",
  "category": "Fasteners",
  "price": 0.35,
  "currency": "MYR",
  "uom": "PCS",
  "stock": 2400,
  "description": "Grade 8 zinc-plated hexagon nut to suit M12 coarse thread."
}
```

</details>

- tool call `add_to_shortlist` `{"items": [{"product_id": "P-0004", "quantity": 2}]}`

<details><summary>tool result: add_to_shortlist</summary>

```json
{
  "status": "ok",
  "added": [
    {
      "id": "P-0004",
      "name": "Hex Nut M12",
      "quantity": 2
    }
  ],
  "rejected": [],
  "warnings": []
}
```

</details>


**Agent:** Added 2 × Hex Nut M12 (FST-HN-M12) to your shortlist.

---

**User:** do you sell a flux capacitor

- tool call `search_products` `{"query": "flux capacitor"}`

<details><summary>tool result: search_products</summary>

```json
{
  "status": "needs_clarification",
  "query": "flux capacitor",
  "question": "Did you mean HRC Fuse 100A (FUS-HRC-100)?",
  "choices": [
    {
      "n": 1,
      "id": "P-0027",
      "name": "HRC Fuse 100A",
      "code": "FUS-HRC-100",
      "price": 45.0,
      "currency": "MYR",
      "uom": "PCS"
    }
  ]
}
```

</details>


**Agent:** Did you mean HRC Fuse 100A (FUS-HRC-100)?

1. HRC Fuse 100A (FUS-HRC-100) — MYR 45.00 per PCS

---

Final shortlist state: `[{"product_id": "P-0004", "name": "Hex Nut M12", "code": "FST-HN-M12", "unit_price": 0.35, "currency": "MYR", "uom": "PCS", "quantity": 2}]`

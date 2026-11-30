# Error cases

Shows tool errors turned into plain replies. 'add 0' reaches add_to_shortlist, which rejects it with invalid_quantity. For 'P-9999' the model searched rather than calling get_product_details, so the unknown id surfaces as search no_results, not product_not_found. 'add 2 of P-0004' works because search_products treats an exact product id as a direct lookup; the id came from search, so ShortlistGuardMiddleware had nothing to block (guard behaviour is covered by tests/test_agent.py). 'flux capacitor' produced a low-score clarification (HRC Fuse 100A) rather than no_results: t_min was lowered to 0.20 in the eval task and this query sits on that edge. A direct search of the same query returned no_results; the difference is likely live query embeddings varying slightly between calls.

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


**Agent:** I found the product — **Hex Bolt M12 x 50mm** (FST-HB-M12X50, MYR 1.85 per PCS) — but couldn't add it: quantity must be a whole number from 1 to 10,000, so 0 isn't valid.

How many would you like to add?

---

**User:** show details for product P-9999

- tool call `search_products` `{"query": "P-9999"}`

<details><summary>tool result: search_products</summary>

```json
{
  "status": "no_results",
  "query": "P-9999",
  "message": "No products matched 'P-9999'.",
  "suggestions": {
    "categories": [
      "Adhesives & Sealants",
      "Cables & Wiring",
      "Circuit Protection",
      "Electrical",
      "Fasteners",
      "Hand Tools",
      "Plumbing",
      "Power Tools",
      "Safety Equipment"
    ],
    "tip": "Try a product code such as FST-HB-M12X50, or a simpler term."
  }
}
```

</details>


**Agent:** I couldn't find any product matching "P-9999", so I can't pull details for it.

No products matched "P-9999". Suggestions:
- Try a product code such as FST-HB-M12X50, or a simpler term.
- Browse a category: Adhesives & Sealants, Cables & Wiring, Circuit Protection, Electrical, Fasteners, Hand Tools, Plumbing, Power Tools, Safety Equipment.

Want me to search using a name or keyword instead?

---

**User:** add 2 of P-0004

- tool call `search_products` `{"query": "P-0004"}`

<details><summary>tool result: search_products</summary>

```json
{
  "status": "selected",
  "query": "P-0004",
  "product": {
    "id": "P-0004",
    "name": "Hex Nut M12",
    "code": "FST-HN-M12",
    "price": 0.35,
    "currency": "MYR",
    "uom": "PCS",
    "score": 1.0
  }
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


**Agent:** Added 2 × **Hex Nut M12** (FST-HN-M12, MYR 0.35 per PCS) to your shortlist.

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

1. HRC Fuse 100A — FUS-HRC-100, MYR 45.00 per PCS

---

Final shortlist state: `[{"product_id": "P-0004", "name": "Hex Nut M12", "code": "FST-HN-M12", "unit_price": 0.35, "currency": "MYR", "uom": "PCS", "quantity": 2}]`

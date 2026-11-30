# State across turns, merged quantities, batch add

Shows shortlist state across turns on one thread. Look for: 'add 5 more of the hex bolts' resolved to P-0001 from conversation context with no new search, and the shortlist reducer merging it into the existing line. The plural turn 'add 3 cable ties and 2 safety helmets' is kept as it ran: 'cable ties' does not hit the keyword exact match (the singular 'cable tie' does), so search returned needs_clarification. 'safety helmet' resolved to P-0048 (selected), but the agent held the whole request pending the cable-tie choice: it relayed only the cable-ties question, and nothing was added that turn. The next turn is a code-based batch: one add_to_shortlist call with two items, one of them merging into P-0001. Totals come from get_shortlist, not from the model.

**User:** add 10 FST-HB-M12X50


**Agent:** I'll search for that product first.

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

- tool call `add_to_shortlist` `{"items": [{"product_id": "P-0001", "quantity": 10}]}`

<details><summary>tool result: add_to_shortlist</summary>

```json
{
  "status": "ok",
  "added": [
    {
      "id": "P-0001",
      "name": "Hex Bolt M12 x 50mm",
      "quantity": 10
    }
  ],
  "rejected": [],
  "warnings": []
}
```

</details>


**Agent:** Added 10 × Hex Bolt M12 x 50mm (FST-HB-M12X50) to your shortlist.

---

**User:** also 5 of the PVC cable 2.5mm

- tool call `search_products` `{"query": "PVC cable 2.5mm"}`

<details><summary>tool result: search_products</summary>

```json
{
  "status": "selected",
  "query": "PVC cable 2.5mm",
  "product": {
    "id": "P-0011",
    "name": "PVC Cable 2.5mm",
    "code": "CBL-PVC-25 ",
    "price": 1.75,
    "currency": "MYR",
    "uom": "MTR",
    "score": 1.45
  }
}
```

</details>

- tool call `add_to_shortlist` `{"items": [{"product_id": "P-0011", "quantity": 5}]}`

<details><summary>tool result: add_to_shortlist</summary>

```json
{
  "status": "ok",
  "added": [
    {
      "id": "P-0011",
      "name": "PVC Cable 2.5mm",
      "quantity": 5
    }
  ],
  "rejected": [],
  "warnings": []
}
```

</details>


**Agent:** Added 5 × PVC Cable 2.5mm (CBL-PVC-25) to your shortlist.

---

**User:** add 5 more of the hex bolts

- tool call `add_to_shortlist` `{"items": [{"product_id": "P-0001", "quantity": 5}]}`

<details><summary>tool result: add_to_shortlist</summary>

```json
{
  "status": "ok",
  "added": [
    {
      "id": "P-0001",
      "name": "Hex Bolt M12 x 50mm",
      "quantity": 5
    }
  ],
  "rejected": [],
  "warnings": []
}
```

</details>


**Agent:** Added 5 more Hex Bolt M12 x 50mm to your shortlist.

---

**User:** add 3 cable ties and 2 safety helmets

- tool call `search_products` `{"query": "cable ties"}`
- tool call `search_products` `{"query": "safety helmet"}`

<details><summary>tool result: search_products</summary>

```json
{
  "status": "needs_clarification",
  "query": "cable ties",
  "question": "I found 5 products that could match 'cable ties'. Which one did you mean?",
  "choices": [
    {
      "n": 1,
      "id": "P-0019",
      "name": "Cable Tie 200mm",
      "code": "CBL-TIE-200",
      "price": 0.05,
      "currency": "MYR",
      "uom": "PCS"
    },
    {
      "n": 2,
      "id": "P-0014",
      "name": "Flexible Cable 0.75mm",
      "code": "CBL-FLX-075",
      "price": 0.9,
      "currency": "MYR",
      "uom": "MTR"
    },
    {
      "n": 3,
      "id": "P-0011",
      "name": "PVC Cable 2.5mm",
      "code": "CBL-PVC-25 ",
      "price": 1.75,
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
      "id": "P-0020",
      "name": "Cable Trunking 25 x 16mm",
      "code": "CBL-TRK-25X16",
      "price": 4.5,
      "currency": "MYR",
      "uom": "MTR"
    }
  ]
}
```

</details>


<details><summary>tool result: search_products</summary>

```json
{
  "status": "selected",
  "query": "safety helmet",
  "product": {
    "id": "P-0048",
    "name": "Safety Helmet",
    "code": "SFT-HLM-WHT",
    "price": 22.0,
    "currency": "MYR",
    "uom": "PCS",
    "score": 1.4
  }
}
```

</details>


**Agent:** I found 5 products that could match 'cable ties'. Which one did you mean?

1. Cable Tie 200mm (CBL-TIE-200) — 0.05 MYR / PCS
2. Flexible Cable 0.75mm (CBL-FLX-075) — 0.90 MYR / MTR
3. PVC Cable 2.5mm (CBL-PVC-25) — 1.75 MYR / MTR
4. Cable Lug 2.5mm (CBL-LUG-25) — 0.22 MYR / PCS
5. Cable Trunking 25 x 16mm (CBL-TRK-25X16) — 4.50 MYR / MTR

---

**User:** add 3 FST-HN-M12 and 2 more FST-HB-M12X50

- tool call `search_products` `{"query": "FST-HN-M12"}`

<details><summary>tool result: search_products</summary>

```json
{
  "status": "selected",
  "query": "FST-HN-M12",
  "product": {
    "id": "P-0004",
    "name": "Hex Nut M12",
    "code": "FST-HN-M12",
    "price": 0.35,
    "currency": "MYR",
    "uom": "PCS",
    "score": 1.254
  }
}
```

</details>

- tool call `add_to_shortlist` `{"items": [{"product_id": "P-0004", "quantity": 3}, {"product_id": "P-0001", "quantity": 2}]}`

<details><summary>tool result: add_to_shortlist</summary>

```json
{
  "status": "ok",
  "added": [
    {
      "id": "P-0004",
      "name": "Hex Nut M12",
      "quantity": 3
    },
    {
      "id": "P-0001",
      "name": "Hex Bolt M12 x 50mm",
      "quantity": 2
    }
  ],
  "rejected": [],
  "warnings": []
}
```

</details>


**Agent:** Added 3 × Hex Nut M12 (FST-HN-M12) and 2 more Hex Bolt M12 x 50mm to your shortlist.

Note: the cable ties and safety helmets from your earlier request haven't been added yet — you still need to pick which cable tie you meant (1–5).

---

**User:** show my shortlist

- tool call `get_shortlist` `{}`

<details><summary>tool result: get_shortlist</summary>

```json
{
  "status": "ok",
  "items": [
    {
      "id": "P-0001",
      "name": "Hex Bolt M12 x 50mm",
      "quantity": 17,
      "uom": "PCS",
      "unit_price": 1.85,
      "line_total": 31.45
    },
    {
      "id": "P-0011",
      "name": "PVC Cable 2.5mm",
      "quantity": 5,
      "uom": "MTR",
      "unit_price": 1.75,
      "line_total": 8.75
    },
    {
      "id": "P-0004",
      "name": "Hex Nut M12",
      "quantity": 3,
      "uom": "PCS",
      "unit_price": 0.35,
      "line_total": 1.05
    }
  ],
  "totals": {
    "MYR": 41.25
  },
  "excluded_from_total": []
}
```

</details>


**Agent:** Here's your shortlist:

| Item | Qty | Unit Price | Line Total |
|---|---|---|---|
| Hex Bolt M12 x 50mm | 17 PCS | 1.85 MYR | 31.45 MYR |
| PVC Cable 2.5mm | 5 MTR | 1.75 MYR | 8.75 MYR |
| Hex Nut M12 | 3 PCS | 0.35 MYR | 1.05 MYR |

**Total: 41.25 MYR**

Still pending: the cable ties (need you to pick 1–5) and 2 safety helmets.

---

Final shortlist state: `[{"product_id": "P-0001", "name": "Hex Bolt M12 x 50mm", "code": "FST-HB-M12X50", "unit_price": 1.85, "currency": "MYR", "uom": "PCS", "quantity": 17}, {"product_id": "P-0011", "name": "PVC Cable 2.5mm", "code": "CBL-PVC-25 ", "unit_price": 1.75, "currency": "MYR", "uom": "MTR", "quantity": 5}, {"product_id": "P-0004", "name": "Hex Nut M12", "code": "FST-HN-M12", "unit_price": 0.35, "currency": "MYR", "uom": "PCS", "quantity": 3}]`

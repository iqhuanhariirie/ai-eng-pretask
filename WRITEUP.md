<!-- DRAFT: candidate to rewrite in own words -->
# Write-up

## 1. How the scoring works

Each product gets `score = 0.6·S + 0.4·K + 0.35 (exact) + 0.10 (agree)` (`src/catalog_agent/services/search.py`).

- **S** is embedding cosine similarity, rescaled as `clamp((cos − 0.20) / (0.65 − 0.20), 0, 1)`.
- **K** is the share of query tokens found in the product's name and code. It is floored at 0.9 when the whole
  compacted query appears inside the compacted name or code, so `HB-M12X50` still finds `FST-HB-M12X50`.
- **exact** (+0.35) applies when the compacted query equals the compacted code or name.
- **agree** (+0.10) applies when the product is in the top 5 of both legs.

The tool auto-selects only if the top score is ≥ 0.80 and leads the second by ≥ 0.15. If the top score is
≥ `t_min` (0.20) it asks for clarification with up to five choices, and below that it returns no_results.

Semantic gets the larger weight because most eval queries are paraphrases, but codes must still win outright,
hence the exact bonus. The trade-off I accepted is a conservative
auto-select: 6/20 eval queries auto-select and none of them is wrong, so the user is asked to clarify more
often. Lowering `t_min` to 0.20 made the lists longer for weak queries ("hard hat with vents" went from 1 choice
to 3). It can also turn a nonsense query into a weak clarification: in demo 3, "flux capacitor" got "Did you
mean HRC Fuse 100A?" instead of no_results.

The keyword leg reads names and codes only, so words that appear only in a description ("galvanised",
"brass") do not help it. The plain hex bolt and the HD galvanised one both get S = 1.00, as do the two
"Cable Gland PG16" rows, and each pair ties on score. That is why I fail two queries the baseline passes. I also
do no stemming: "cable ties" is not an exact match for "Cable Tie", so demo 2 got a clarification there.

Auto-select would go wrong when an exact match points at the wrong row. "TORQMAX" is the *name* of placeholder
row P-0042 and the *code* of the real wrench P-0043. Both get the exact bonus and the 0.02 gap forces a
clarification, but a placeholder with a slightly better semantic score would clear the margin and be selected.
The same applies to a correctly typed code whose catalogue row is itself wrong.

## 2. What I verified about CatalogService

I read the service and data, then wrote characterization tests that pin what they actually do
(`tests/test_service_quirks.py`), and pinned the kit files by SHA-256 to upstream commit a9a321d
(`tests/test_kit_integrity.py`). What I found:

- `search(category=...)` builds a filtered list and never uses it. `search("cable", category="Plumbing")`
  returns Cables & Wiring rows.
- `page_mode="legacy"` clamps an out-of-range offset to the last page, so offset 100 returns the same rows as
  offset 10 instead of an empty page.
- `search_async` is `asyncio.sleep(0)` followed by the sync call, so it is not async I/O.
- Data: code `"CBL-PVC-25 "` with a trailing space, en-dash code `MCB–63A–C`, case-only duplicate codes
  (P-0030/31), P-0055 with name and code swapped, the TORQMAX placeholder, identical names (P-0017/18),
  "Electrical" vs "Electricals", null price, null stock, non-`P-` ids, and a 3,635-character description
  (P-0061). No injected instructions in the descriptions.

So I use only `get_product`, `all_products` and `list_categories`, and I do my own ranking. Normalization
(NFKC, dash folding, a compact form) absorbs the code quirks, and duplicate categories are collapsed in the
suggestions.

The libraries needed checking too. `langgraph==1.0.3` with an unpinned `langgraph-prebuilt` fails to import
`create_agent` (`ImportError: cannot import name 'ExecutionInfo' from 'langgraph.runtime'`), so
`requirements.txt` pins `langgraph-prebuilt==1.0.2`, `langgraph-checkpoint==3.0.1` and `langchain-core==1.0.7`.
The brief's annotation `Annotated[Optional[List[Dict]], add_shortlist_items]` does not work as intended:
langgraph stores the first write raw without calling the reducer, so a replace signal became the shortlist
itself. I annotated it as `List[Dict]`, and `tests/test_reducers.py` keeps a test that pins the `Optional`
behaviour. `selected_product` needed a last-wins reducer, because two parallel searches in one turn otherwise
raise `InvalidUpdateError`.

## 3. Eval numbers

From `results/eval_report.md` (offline, using the committed embedding cache, so it is deterministic):

| run | top-1 correct | wrong auto-selects |
|---|---|---|
| baseline (`CatalogService.search`) | 10/20 | - |
| before (`t_min` 0.35) | 12/20 | 0 |
| after (`t_min` 0.20) | 15/20 | 0 |

The one change was lowering `t_min` from 0.35 to 0.20. In the before run, "disposable hand protection",
"fluorescent worker jacket" and "spike arrestor for switchboard" already ranked the right product first, but
scored 0.236 / 0.314 / 0.347, so the tool returned no_results. I rejected `s_ceil` 0.80 and `w_sem` 0.7, which
both scored 14/20. I picked the change by looking at failures on the same 20 queries, and there is no held-out
set, so 15/20 is optimistic.

Still failing after: heavy duty galvanised hex bolt m12, brass cable gland pg16, TORQMAX, elcb, dynabolt.
Before failed those five plus the three fixed queries above, and no query newly failed. Baseline failures: armoured cable 6mm, TORQMAX, wd40, elcb, hard hat with vents, rust loosener can, disposable
hand protection, fluorescent worker jacket, spike arrestor for switchboard, dynabolt.

The two systems fail different queries: mine wins on vocabulary gaps (wd40, hard hat with vents), the
baseline on description-only words (galvanised, brass). Both fail jargon (elcb, dynabolt) and TORQMAX.

## 4. Stopping invented product ids

There are two layers. `ShortlistGuardMiddleware` inspects every `add_to_shortlist` call the model proposes,
and if an id is not in `seen_product_ids` it re-prompts the model once with a note to search first. Then the
tool itself rejects unknown ids (`product_not_found`) and real ids that were never shown (`not_from_search`).
`tests/test_agent.py` covers the guard.

It does not catch everything:
- `get_product_details` marks any real id as seen. In demo 3 the model looked up P-0004 directly and then added
  it, and neither layer fired. Any real id can get past both checks this way.
- The model can map "the second one" to the wrong id that was shown, a real id the user did not mean. Nothing
  stops that.
- The guard retries only once. A second invented id is stopped only by the tool check.

## 5. What I would improve with more time

I would add a reranker (a cheap LLM call choosing among the top candidates) only when the margin is low, aimed at jargon that embeddings miss (elcb = RCCB, dynabolt = anchor bolt). I would
measure it as a separate eval run against a held-out query set, since the current 20 queries already shaped
the threshold.

## What I dropped to fit 2,000 chars

`fit_budget` (`src/catalog_agent/tools/formatting.py`) drops the description tail first, at a sentence
boundary (hard cut if none fits), then trailing shortlist items with an `omitted` count. Status, errors, ids,
price, stock and the question are never dropped. Decisions need id, price and stock; spec-sheet prose matters
least and is the only thing that overflows (P-0061). Search choices carry no descriptions at all.

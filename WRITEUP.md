# Write-up

## 1. How the scoring works

The tool calculates one score for each product (`src/catalog_agent/services/search.py`):

`score = 0.6·S + 0.4·K + 0.35 (exact) + 0.10 (agree)`

- **S** is the embedding cosine similarity, rescaled as `clamp((cos − 0.20) / (0.65 − 0.20), 0, 1)`.
- **K** is the fraction of query tokens that the product name and code contain. If the full compacted query is
  in the compacted name or code, K is a minimum of 0.9. Thus `HB-M12X50` finds `FST-HB-M12X50`.
- **exact** (+0.35): the compacted query is equal to the compacted code or name.
- **agree** (+0.10): the product is in the top 5 of the two legs.

The tool selects a product automatically only when the top score is 0.80 or more and is 0.15 or more above the
second score. If the top score is `t_min` (0.20) or more, the tool asks the user to clarify and shows a maximum
of five choices. Below `t_min`, the tool returns no_results.

- `t_auto` 0.80: A perfect paraphrase alone gives 0.6. Thus auto-select also needs keyword evidence or an exact
  match.
- `margin` 0.15: This value is larger than the agree bonus (0.10), thus agreement alone cannot break a tie. It
  is smaller than the exact bonus (0.35), thus one exact match can break a tie.
- `s_floor` 0.20: The median cosine of non-matching query/product pairs is 0.23. Thus unrelated text gives an S
  of approximately 0.
- `s_ceil` 0.65: This value is a first estimate, and I did not calibrate it. The median top cosine on the eval is
  0.685. Thus S is 1.00 for the best few products on most queries.

Semantic similarity has the larger weight because most eval queries are paraphrases. But a code must always
win, thus the exact bonus. I accepted a conservative auto-select: 6/20 eval queries auto-select, and none of
them is wrong. The cost is that users must clarify more frequently.

The low `t_min` can change nonsense into a weak clarification. In demo 3, "flux capacitor" gave "Did you mean
HRC Fuse 100A (FUS-HRC-100)?" and not no_results. A manual test shows a clearer example: "nintendo switch"
showed the two switched sockets. "switch" is a substring of "Switched", thus K = 0.5. The semantic score of
P-0030 was almost zero (S = 0.05). But P-0030 was in the top 5 of the two legs and received the agree bonus.
Its score was 0.33, above `t_min`. The model only gave the choices from the tool, as the prompt tells it. Thus
a different chat model cannot correct this problem. The correction must be in the scoring.

The keyword leg reads only names and codes. Thus words that occur only in a description ("galvanised",
"brass") do not help it. Because S saturates, "heavy duty galvanised hex bolt m12" has three products at
S = 1.00, and "brass cable gland pg16" has two. Thus the correct row has the same score as a wrong row. For
this reason, my tool fails two queries that the baseline passes. Also, there is no stemming: "cable ties" is
not an exact match for "Cable Tie".

Auto-select can select a wrong row when an exact match points to that row. "TORQMAX" is the *name* of the
placeholder row P-0042 and the *code* of the real wrench P-0043. The two rows receive the exact bonus. The
placeholder is already first (1.45 vs 1.43), thus the tool shows it as choice 1. Only the 0.02 difference
prevents auto-select. The tool selects the placeholder if its S lead increases by approximately 0.2
(0.6 × ΔS must cover the remaining 0.13), or if only one row is an exact match.

## 2. What I verified about CatalogService

I read the service and the data. Then I wrote characterization tests that record the actual behavior
(`tests/test_service_quirks.py`). I also pinned the kit files by SHA-256 to upstream commit a9a321d
(`tests/test_kit_integrity.py`). I found these problems:

- `search(category=...)` makes a filtered list but does not use it. `search("cable", category="Plumbing")`
  returns Cables & Wiring rows.
- `page_mode="legacy"` moves an out-of-range offset to the last page. Thus offset 100 returns the same rows as
  offset 10, not an empty page.
- `search_async` is `asyncio.sleep(0)` and then the sync call. It is not async I/O.
- Data: code `"CBL-PVC-25 "` with a trailing space, en-dash code `MCB–63A–C`, case-only duplicate codes
  (P-0030/31), P-0055 with name and code swapped, the TORQMAX placeholder, identical names (P-0017/18),
  "Electrical" and "Electricals", null price, null stock, non-`P-` ids, and a 3,635-character description
  (P-0061). The descriptions do not contain injected instructions.

Thus I use only `get_product`, `all_products` and `list_categories`, and my tool does its own ranking.
Normalization (NFKC, dash folding, a compact form) removes the code problems. The tool merges duplicate
categories.

I also examined the libraries. `langgraph==1.0.3` with an unpinned `langgraph-prebuilt` cannot import
`create_agent` (`ImportError: cannot import name 'ExecutionInfo' from 'langgraph.runtime'`). Thus
`requirements.txt` pins `langgraph-prebuilt==1.0.2`, `langgraph-checkpoint==3.0.1` and `langchain-core==1.0.7`.

The annotation in the brief, `Annotated[Optional[List[Dict]], add_shortlist_items]`, does not operate
correctly. Langgraph keeps the first write without a call to the reducer. Thus a replace signal became the
shortlist. I changed the annotation to `List[Dict]`, and `tests/test_reducers.py` records the `Optional`
behavior. `selected_product` needs a last-wins reducer. Without it, two parallel searches in one turn cause
`InvalidUpdateError`.

## 3. Eval numbers

These numbers are from `results/eval_report.md`. The run is offline and uses the committed embedding cache,
thus it is deterministic.

| run | top-1 correct | wrong auto-selects |
|---|---|---|
| baseline (`CatalogService.search`) | 10/20 | - |
| before (`t_min` 0.35) | 12/20 | 0 |
| after (`t_min` 0.20) | 15/20 | 0 |

I made one change: I decreased `t_min` from 0.35 to 0.20. This change does not change the ranking. If I count
only the top-ranked id and ignore the status, before and after both give 15/20. The +3 comes only from
correctly ranked queries that returned no_results before. "Disposable hand protection", "fluorescent worker
jacket" and "spike arrestor for switchboard" had the correct product first. But their scores (0.236 / 0.314 /
0.347) were below the old limit.

The eval counts no_results as a miss, because the user receives nothing. The cost of the change is that weak
and nonsense queries now go to clarification (flux capacitor, section 1). I also measured two formula changes
against the before config: `s_ceil` 0.80 and `w_sem` 0.70. Each gave 14/20. I selected the change from
failures on the same 20 queries, and there is no held-out set. Thus 15/20 is optimistic.

After the change, these queries fail: heavy duty galvanised hex bolt m12, brass cable gland pg16, TORQMAX,
elcb, dynabolt. No query started to fail.

The two systems fail different queries. My tool is better on vocabulary gaps (wd40, hard hat with vents). The
baseline is better on words that occur only in descriptions (galvanised, brass). The two systems fail on
jargon (elcb, dynabolt) and on TORQMAX.

## 4. How the agent prevents invented product ids

There are two layers:

1. `ShortlistGuardMiddleware` examines each `add_to_shortlist` call from the model. If an id is not in
   `seen_product_ids`, the middleware prompts the model one more time and tells it to search first.
2. The tool rejects unknown ids (`product_not_found`). It also rejects real ids that the tool did not show
   (`not_from_search`).

`tests/test_agent.py` covers the guard. These are the limits:

- The model can look up any real id, and then that id is "seen". `get_product_details` marks it, and
  `search_products` resolves an exact id as a direct lookup. In demo 3, the model searched "P-0004" and then
  added it. Neither layer stopped it. This is correct when the user typed the id. But if the model guesses a
  real id and looks it up first, the two layers do not stop it.
- No layer prevents the model from mapping "the second one" to the wrong shown id.
- The guard tries again only one time. If the model invents a second id, only the tool check stops it.

## 5. What I can improve with more time

- Add a reranker (a cheap LLM call that selects from the top candidates). Use it only when the margin is small.
  Its target is jargon that embeddings do not find (elcb = RCCB, dynabolt = anchor bolt). Measure it in a
  separate eval run on a held-out query set, because the current 20 queries already set the threshold.
- Validate `t_min` 0.20 with `s_ceil` 0.80 on held-out queries. Offline, this combination gives 16/20.
- Add queries that must match nothing (ps5, nintendo switch, flux capacitor), and report false clarifications
  for each run. The eval rewards only found products, thus it cannot show this failure.
- Test a relevance guard against these queries. Give the agree bonus only when S is meaningful (for example,
  S ≥ 0.2). A partial keyword match without semantic support must not cause a clarification.

## What I removed to fit 2,000 characters

`fit_budget` (`src/catalog_agent/tools/formatting.py`) first cuts the description tail at a sentence boundary.
If no boundary fits, it cuts at the limit. Spec-sheet text is the least important part (P-0061). Then it
removes the last entries of the longest list (`items`, `added`, `rejected`, `warnings`). It shows the number of
removed entries in `omitted` / `omitted_<list>`. A removed entry also loses its id and price. The tool always
keeps the status, the totals and the question.

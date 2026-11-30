# Eval report

20 queries from `eval/queries.json`; top-1 = selected product, else first clarification choice, else none (a miss).
Rank-only top-1 = the highest-ranked product regardless of status, so no_results still counts if the ranking was right.

## Change

One parameter: `t_min` 0.35 -> 0.20 (the no_results floor; now the shipped default). Ranking is unchanged: counting the top-ranked id regardless of status, before and after both score 15/20 (rank-only column). The +3 comes only from no longer reporting three correctly ranked queries as no_results: disposable hand protection, fluorescent worker jacket and spike arrestor for switchboard ranked the expected product first, but their top scores (0.236, 0.314, 0.347) were under 0.35. They now get a clarification list with the right product as choice 1. This eval deliberately counts no_results as a miss, because the user gets nothing back. The auto-select gate (`t_auto`, `margin`) is untouched, so the change cannot add a wrong auto-select. Cost: weak and nonsense queries now get a clarification list instead of no_results (dynabolt, top 0.204; in demo 3, 'flux capacitor' got 'Did you mean HRC Fuse 100A (FUS-HRC-100)?'). Formula changes were measured too; see the table below.

Caveat: this change was chosen by looking at the failures on the same 20 queries it is scored on. There is no held-out set, so the 'after' number is optimistic.

## Totals

| run | top-1 correct | rank-only top-1 | auto-selected | wrong auto-selects | clarification | no_results |
|---|---|---|---|---|---|---|
| baseline (CatalogService.search) | 10/20 | - | - | - | - | - |
| before | 12/20 | 15/20 | 6 | 0 | 9 | 5 |
| after | 15/20 | 15/20 | 6 | 0 | 13 | 1 |

## Formula changes also measured

Each applied to the before config (`t_min` 0.35) instead of the `t_min` change.

| change | top-1 correct | rank-only top-1 | wrong auto-selects |
|---|---|---|---|
| `s_ceil` 0.65 -> 0.80 | 14/20 | 16/20 | 0 |
| `w_sem` 0.60 -> 0.70 | 14/20 | 15/20 | 0 |

## Failing queries: baseline

- armoured cable 6mm
- TORQMAX
- wd40
- elcb
- hard hat with vents
- rust loosener can
- disposable hand protection
- fluorescent worker jacket
- spike arrestor for switchboard
- dynabolt

## Failing queries: before

- heavy duty galvanised hex bolt m12
- brass cable gland pg16
- TORQMAX
- elcb
- disposable hand protection
- fluorescent worker jacket
- spike arrestor for switchboard
- dynabolt

## Failing queries: after

- heavy duty galvanised hex bolt m12
- brass cable gland pg16
- TORQMAX
- elcb
- dynabolt

## Before to after

Newly passing:
- disposable hand protection
- fluorescent worker jacket
- spike arrestor for switchboard

Newly failing:
- (none)

## Wrong auto-selects: before

- (none)

## Wrong auto-selects: after

- (none)

## Per query

| query | expected | baseline | before | after |
|---|---|---|---|---|
| hex bolt m12 50 | P-0001 | PASS P-0001 | PASS needs_clarification P-0001 | PASS needs_clarification P-0001 |
| FST-HB-M12X50 | P-0001 | PASS P-0001 | PASS selected P-0001 | PASS selected P-0001 |
| 18 watt led panel | P-0032 | PASS P-0032 | PASS needs_clarification P-0032 | PASS needs_clarification P-0032 |
| heavy duty galvanised hex bolt m12 | P-0002 | PASS P-0002 | FAIL needs_clarification P-0001 | FAIL needs_clarification P-0001 |
| CBL-PVC-25 | P-0011 | PASS P-0011 | PASS selected P-0011 | PASS selected P-0011 |
| mcb 63 amp c curve | P-0024 | PASS P-0024 | PASS needs_clarification P-0024 | PASS needs_clarification P-0024 |
| armoured cable 6mm | P-0022 | FAIL P-0013 | PASS needs_clarification P-0022 | PASS needs_clarification P-0022 |
| brass cable gland pg16 | P-0018 | PASS P-0018 | FAIL needs_clarification P-0017 | FAIL needs_clarification P-0017 |
| TORQMAX | P-0043 | FAIL P-0042 | FAIL needs_clarification P-0042 | FAIL needs_clarification P-0042 |
| wd40 | P-0055 | FAIL - | PASS selected P-0055 | PASS selected P-0055 |
| elcb | P-0026 | FAIL - | FAIL no_results - | FAIL no_results - |
| hard hat with vents | P-0049 | FAIL P-0016 | PASS needs_clarification P-0049 | PASS needs_clarification P-0049 |
| rust loosener can | P-0055 | FAIL P-0061 | PASS needs_clarification P-0055 | PASS needs_clarification P-0055 |
| disposable hand protection | P-0050 | FAIL P-0029 | FAIL no_results - | PASS needs_clarification P-0050 |
| fluorescent worker jacket | P-0052 | FAIL - | FAIL no_results - | PASS needs_clarification P-0052 |
| spike arrestor for switchboard | P-0029 | FAIL P-0002 | FAIL no_results - | PASS needs_clarification P-0029 |
| dynabolt | P-0007 | FAIL - | FAIL no_results - | FAIL needs_clarification P-0009 |
| tape measure 5m | P-0041 | PASS P-0041 | PASS selected P-0041 | PASS selected P-0041 |
| 8 way distribution board | P-0028 | PASS P-0028 | PASS selected P-0028 | PASS selected P-0028 |
| steel toe boots size 7 | P-0053 | PASS P-0053 | PASS selected P-0053 | PASS selected P-0053 |

## Diagnostics for failing queries: before

| query | status | top score | margin | expected rank | expected product |
|---|---|---|---|---|---|
| heavy duty galvanised hex bolt m12 | needs_clarification | 0.9 | 0.0 | 2 | score 0.900 = sem 1.00, kw 0.50, exact -, agree y |
| brass cable gland pg16 | needs_clarification | 1.0 | 0.0 | 2 | score 1.000 = sem 1.00, kw 0.75, exact -, agree y |
| TORQMAX | needs_clarification | 1.45 | 0.02 | 2 | score 1.430 = sem 0.97, kw 1.00, exact code, agree y |
| elcb | no_results | 0.17 | 0.051 | 2 | score 0.120 = sem 0.20, kw 0.00, exact -, agree n |
| disposable hand protection | no_results | 0.236 | 0.023 | 1 | score 0.236 = sem 0.39, kw 0.00, exact -, agree n |
| fluorescent worker jacket | no_results | 0.314 | 0.142 | 1 | score 0.314 = sem 0.52, kw 0.00, exact -, agree n |
| spike arrestor for switchboard | no_results | 0.347 | 0.015 | 1 | score 0.347 = sem 0.58, kw 0.00, exact -, agree n |
| dynabolt | no_results | 0.204 | 0.001 | 13 | score 0.107 = sem 0.18, kw 0.00, exact -, agree n |

## Diagnostics for failing queries: after

| query | status | top score | margin | expected rank | expected product |
|---|---|---|---|---|---|
| heavy duty galvanised hex bolt m12 | needs_clarification | 0.9 | 0.0 | 2 | score 0.900 = sem 1.00, kw 0.50, exact -, agree y |
| brass cable gland pg16 | needs_clarification | 1.0 | 0.0 | 2 | score 1.000 = sem 1.00, kw 0.75, exact -, agree y |
| TORQMAX | needs_clarification | 1.45 | 0.02 | 2 | score 1.430 = sem 0.97, kw 1.00, exact code, agree y |
| elcb | no_results | 0.17 | 0.051 | 2 | score 0.120 = sem 0.20, kw 0.00, exact -, agree n |
| dynabolt | needs_clarification | 0.204 | 0.001 | 13 | score 0.107 = sem 0.18, kw 0.00, exact -, agree n |

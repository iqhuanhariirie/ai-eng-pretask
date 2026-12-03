# Product catalog agent

A LangChain 1.0.4 agent (`create_agent`, DeepSeek `deepseek-flash` chat model) that searches a 63-product catalog, asks for
clarification when a query is ambiguous, and keeps a shortlist across turns. Search is hybrid: keyword
matching on name and code plus OpenAI `text-embedding-3-small` similarity, with a cached vector file so the
eval runs offline.

## Where to find the deliverables

- **Write-up:** [WRITEUP.md](WRITEUP.md)
- **Demo transcripts** (in [demo/](demo/)):
  1. [Ambiguous search: clarification, then selection](demo/01_ambiguous.md)
  2. [State across turns: shortlist with merged quantities](demo/02_multi_turn.md)
  3. [Error cases, handled gracefully](demo/03_errors.md)
- **Eval results:** [results/eval_report.md](results/eval_report.md)
- **Kit notes** (catalog service, data): [KIT_README.md](KIT_README.md)

## Setup

Python 3.12 and [uv](https://docs.astral.sh/uv/):

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
cp .env.example .env   # then fill in the keys (PowerShell: Copy-Item .env.example .env)
```

`.env` keys:

| key | used by |
|---|---|
| `DEEPSEEK_API_KEY` | the agent's chat model (`chat.py`, `run_demo.py`) |
| `OPENAI_API_KEY` | query embeddings at run time, and `build_embeddings.py` |

Tests and the eval need neither key.

The versions in `requirements.txt` are pinned on purpose: `langgraph==1.0.3` with a newer
`langgraph-prebuilt` fails to import `create_agent` (see WRITEUP.md, section 2).

## Running

Run everything from the repo root with `src` and the repo root on `PYTHONPATH`. On Windows the separator is
`;` (`PYTHONPATH="src;."`), on POSIX it is `:` (`PYTHONPATH="src:."`). The examples use Windows paths in
Git Bash; on POSIX use `.venv/bin/python`.

```sh
# Tests (pytest reads pythonpath from pyproject.toml, no PYTHONPATH needed)
.venv/Scripts/python.exe -m pytest

# Offline eval: baseline vs "before" vs "after" scoring; no keys, no network.
# Prints the report and rewrites results/eval_report.md.
PYTHONPATH="src;." .venv/Scripts/python.exe scripts/run_eval.py

# Interactive chat (needs both keys). --debug prints tool calls and results.
PYTHONPATH="src;." .venv/Scripts/python.exe scripts/chat.py --debug

# Re-run the three demo scenarios live and rewrite demo/*.md (needs both keys).
# The transcript headers describe the committed run; re-check them after a re-run.
PYTHONPATH="src;." .venv/Scripts/python.exe scripts/run_demo.py

# Rebuild cache/embeddings.json for every product text and eval query (needs OPENAI_API_KEY).
PYTHONPATH="src;." .venv/Scripts/python.exe scripts/build_embeddings.py
```

macOS / Linux (note `:` as the separator and `.venv/bin/python`):

```sh
.venv/bin/python -m pytest
PYTHONPATH="src:." .venv/bin/python scripts/run_eval.py
PYTHONPATH="src:." .venv/bin/python scripts/chat.py --debug
```

PowerShell (Windows): set the path once per session, then run any script:

```powershell
$env:PYTHONPATH = "src;."
.venv\Scripts\python.exe scripts\chat.py --debug
```

### Try the agent

In `chat.py`, type these in order (`quit` to exit; the shortlist lives in memory and resets on restart):

1. `I need a cable gland pg16`: the tool returns choices; the agent relays them without adding its own question
2. `the brass one`: the agent calls `get_product_details(P-0018)`
3. `add 10 FST-HB-M12X50`, then `add 3 FST-HN-M12 and 2 more FST-HB-M12X50`: batch add; quantities merge
4. `show my shortlist`: P-0001 x 12 plus P-0004 x 3, with the total from `get_shortlist`
5. `add 0 of FST-HB-M12X50` and `show details for P-9999`: invalid quantity and product not found

The eval is deterministic because it reads query and product vectors from the committed
`cache/embeddings.json`. Live chat embeds new queries through the API, so scores on weak queries can move
slightly between calls.

## Modules

| path | what it does |
|---|---|
| `catalog/` | the kit's `CatalogService` (unchanged; `tests/test_kit_integrity.py` pins it by SHA-256) |
| `src/catalog_agent/services/` | `normalize.py` (NFKC, dash folding, compact form), `keyword.py` (name/code keyword leg), `embeddings.py` (cached embedding store), `search.py` (`HybridSearch`, `ScoringConfig`: scoring and the selected / needs_clarification / no_results decision) |
| `src/catalog_agent/state/` | agent state and reducers: shortlist merge/replace, last-wins `selected_product`, `seen_product_ids` |
| `src/catalog_agent/tools/` | the four tools (`search_products`, `get_product_details`, `add_to_shortlist`, `get_shortlist`) and `formatting.py` (2,000-char result budget) |
| `src/catalog_agent/agent/` | `build_agent()`, system prompt, `ShortlistGuardMiddleware` |
| `scripts/` | eval, chat, demo and embedding-cache scripts |
| `tests/` | unit, integration and service-characterization tests |

The agent must be run async (`await agent.ainvoke(...)`): `search_products` is an async tool and the
middleware implements only `awrap_model_call`. State is kept per `thread_id` by an in-memory checkpointer:

```python
from catalog_agent.agent.agent import build_agent

agent = build_agent()
state = await agent.ainvoke(
    {"messages": [("user", "I need a cable gland pg16")]},
    {"configurable": {"thread_id": "demo"}},
)
```

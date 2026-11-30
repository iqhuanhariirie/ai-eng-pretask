"""Run the three demo scenarios live (DeepSeek + OpenAI) and write markdown transcripts to demo/.

Run from the repo root: PYTHONPATH="src;." .venv/Scripts/python.exe scripts/run_demo.py
"""

import asyncio
import json
import logging
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, ToolMessage

from catalog_agent.agent.agent import build_agent

OUT = Path("demo")

# The header strings describe the committed run in demo/; re-check them against the transcripts after any re-run.
SCENARIOS = {
    "01_ambiguous": ("Ambiguous search, clarification, selection", (
        "Shows the clarification flow. 'cable gland pg16' matches two products with the same name "
        "(plain and brass), so search_products returns needs_clarification with five numbered choices. "
        "Look for the agent relaying the tool's question and choices without adding its own question, then "
        "resolving 'the brass one' to P-0018 from the choices and calling get_product_details with that id."
    ), [
        "I need a cable gland pg16",
        "the brass one",
    ]),
    "02_multi_turn": ("State across turns, merged quantities, batch add", (
        "Shows shortlist state across turns on one thread. Look for: 'add 5 more of the hex bolts' resolved "
        "to P-0001 from conversation context with no new search, and the shortlist reducer merging it into "
        "the existing line. The plural turn 'add 3 cable ties and 2 safety helmets' is kept as it ran: "
        "'cable ties' does not hit the keyword exact match (the singular 'cable tie' does), so search "
        "returned needs_clarification. 'safety helmet' resolved to P-0048 (selected), but the agent held the whole "
        "request pending the cable-tie choice: it relayed only the cable-ties question, and nothing was added that "
        "turn. The next turn "
        "is a code-based batch: one add_to_shortlist call with two items, one of them merging into P-0001. "
        "Totals come from get_shortlist, not from the model."
    ), [
        "add 10 FST-HB-M12X50",
        "also 5 of the PVC cable 2.5mm",
        "add 5 more of the hex bolts",
        "add 3 cable ties and 2 safety helmets",
        "add 3 FST-HN-M12 and 2 more FST-HB-M12X50",
        "show my shortlist",
    ]),
    "03_errors": ("Error cases", (
        "Shows tool errors turned into plain replies. 'add 0' reaches add_to_shortlist, which rejects it with "
        "invalid_quantity. For 'P-9999' the model searched rather than calling get_product_details, so the "
        "unknown id surfaces as search no_results, not product_not_found. 'add 2 of P-0004' works because "
        "search_products treats an exact product id as a direct lookup; the id came from search, so "
        "ShortlistGuardMiddleware had nothing to block (guard behaviour is covered by tests/test_agent.py). "
        "'flux capacitor' produced "
        "a low-score clarification (HRC Fuse 100A) rather than no_results: t_min was lowered to 0.20 in the "
        "eval task and this query sits on that edge. A direct search of the same query returned no_results; the "
        "difference is likely live query embeddings varying slightly between calls."
    ), [
        "add 0 of FST-HB-M12X50",
        "show details for product P-9999",
        "add 2 of P-0004",
        "do you sell a flux capacitor",
    ]),
}


class GuardCapture(logging.Handler):
    """Collects whether ShortlistGuardMiddleware fired during the current turn."""

    def __init__(self):
        super().__init__(logging.INFO)
        self.fired = False

    def emit(self, record):
        if "guard_triggered=True" in record.getMessage():
            self.fired = True


def render_turn(user: str, messages: list, guard_fired: bool) -> str:
    out = [f"**User:** {user}\n"]
    for msg in messages:
        if isinstance(msg, AIMessage):
            if msg.content:
                out.append(f"\n**Agent:** {msg.content}\n")
            for call in msg.tool_calls:
                out.append(f"- tool call `{call['name']}` `{json.dumps(call['args'], ensure_ascii=False)}`")
        elif isinstance(msg, ToolMessage):
            try:
                body = json.dumps(json.loads(msg.content), ensure_ascii=False, indent=2)
            except (TypeError, ValueError):
                body = str(msg.content)
            out.append(f"\n<details><summary>tool result: {msg.name}</summary>\n\n```json\n{body}\n```\n\n</details>\n")
    if guard_fired:
        out.append("> Note: ShortlistGuardMiddleware fired this turn (guard_triggered=True): the model proposed "
                   "add_to_shortlist with an id search never returned, and was re-prompted to search first.\n")
    return "\n".join(out)


async def run(name: str, title: str, header: str, turns: list[str], guard: GuardCapture) -> None:
    agent = build_agent()
    config = {"configurable": {"thread_id": name}}
    parts, seen = [f"# {title}\n\n{header}\n"], 0
    for text in turns:
        guard.fired = False
        state = await agent.ainvoke({"messages": [("user", text)]}, config=config)
        new = state["messages"][seen + 1:]  # skip the user message just sent
        seen = len(state["messages"])
        parts.append(render_turn(text, new, guard.fired))
        parts.append("---\n")
    parts.append(f"Final shortlist state: `{json.dumps(state.get('shortlist'), ensure_ascii=False)}`\n")
    (OUT / f"{name}.md").write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote demo/{name}.md")


async def main() -> None:
    load_dotenv()
    guard = GuardCapture()
    mw_log = logging.getLogger("catalog_agent.middleware")
    mw_log.setLevel(logging.INFO)
    mw_log.addHandler(guard)
    OUT.mkdir(exist_ok=True)
    for name, (title, header, turns) in SCENARIOS.items():
        await run(name, title, header, turns, guard)


if __name__ == "__main__":
    asyncio.run(main())

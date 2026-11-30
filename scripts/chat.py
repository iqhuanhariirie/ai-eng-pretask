"""Interactive REPL against DeepSeek. --debug prints tool calls and results."""
import argparse
import asyncio
import logging

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from catalog_agent.agent.agent import build_agent

CONFIG = {"configurable": {"thread_id": "chat"}}


async def main(debug: bool) -> None:
    load_dotenv()
    agent = build_agent()
    while True:
        try:
            text = input("you> ").strip()
        except EOFError:
            break
        if text.lower() in {"quit", "exit"}:
            break
        if not text:
            continue
        async for update in agent.astream({"messages": [HumanMessage(text)]}, CONFIG, stream_mode="updates"):
            for node in update.values():
                for msg in (node or {}).get("messages", []):
                    if isinstance(msg, AIMessage):
                        if debug:
                            for call in msg.tool_calls:
                                print(f"  [tool call] {call['name']} {call['args']}")
                        if msg.content:
                            print(f"assistant> {msg.content}")
                    elif debug and isinstance(msg, ToolMessage):
                        print(f"  [tool result] {msg.content}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    if args.debug:
        logging.basicConfig(level=logging.INFO)
    asyncio.run(main(args.debug))

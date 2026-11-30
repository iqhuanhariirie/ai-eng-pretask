from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_deepseek import ChatDeepSeek
from langgraph.checkpoint.memory import InMemorySaver

from catalog import CatalogService
from catalog_agent.agent.middleware import ShortlistGuardMiddleware
from catalog_agent.agent.prompts import SYSTEM_PROMPT
from catalog_agent.services.embeddings import EmbeddingStore
from catalog_agent.services.search import HybridSearch
from catalog_agent.state.state import AgentState
from catalog_agent.tools.tools import build_tools


def build_agent(model: BaseChatModel | None = None, search: HybridSearch | None = None, checkpointer=None):
    # EmbeddingStore() builds an AsyncOpenAI client itself when OPENAI_API_KEY is set.
    search = search or HybridSearch(CatalogService().all_products(), EmbeddingStore())
    return create_agent(
        model or ChatDeepSeek(model="deepseek-flash", temperature=0),
        tools=build_tools(search),
        system_prompt=SYSTEM_PROMPT,
        middleware=[ShortlistGuardMiddleware()],
        state_schema=AgentState,
        checkpointer=checkpointer or InMemorySaver(),
    )

"""Local LLM integration using LangChain Ollama and LangGraph."""

from __future__ import annotations

from langchain_ollama import ChatOllama
from langgraph.graph import MessagesState, StateGraph
from langgraph.prebuilt import tools_condition

from nodes import make_agent_node, tool_node
from tools import TOOLS

MODEL_NAME = "llama3.2:3b"

_llm = ChatOllama(model=MODEL_NAME)


def build_agent_graph(llm: ChatOllama | None = None):
    """Build and compile the LangGraph tool-calling agent graph."""
    base_llm = llm or _llm
    llm_with_tools = base_llm.bind_tools(TOOLS)

    workflow = StateGraph(MessagesState)
    workflow.add_node("agent", make_agent_node(llm_with_tools))
    workflow.add_node("tools", tool_node)
    workflow.set_entry_point("agent")
    workflow.add_conditional_edges("agent", tools_condition)
    workflow.add_edge("tools", "agent")
    return workflow.compile()


_graph = build_agent_graph(_llm)


def generate_chat_response(query: str, model: str | None = None) -> str:
    """Send a user query through the LangGraph agent and return the final reply text."""
    graph = _graph if not model or model == MODEL_NAME else build_agent_graph(ChatOllama(model=model))
    result = graph.invoke({"messages": [("user", query)]})
    return str(result["messages"][-1].content)

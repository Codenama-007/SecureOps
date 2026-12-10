"""Local LLM integration using LangChain Ollama and LangGraph."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from langchain_core.messages import AIMessageChunk
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import MessagesState, StateGraph
from langgraph.prebuilt import tools_condition

from nodes import make_agent_node, tool_node
from tools import TOOLS

MODEL_NAME = "llama3.2:3b"

_llm = ChatOllama(model=MODEL_NAME)
_checkpointer = MemorySaver()


def build_agent_graph(llm: ChatOllama | None = None, checkpointer: MemorySaver | None = _checkpointer):
    """Build and compile the LangGraph tool-calling agent graph."""
    base_llm = llm or _llm
    llm_with_tools = base_llm.bind_tools(TOOLS)

    workflow = StateGraph(MessagesState)
    workflow.add_node("agent", make_agent_node(llm_with_tools))
    workflow.add_node("tools", tool_node)
    workflow.set_entry_point("agent")
    workflow.add_conditional_edges("agent", tools_condition)
    workflow.add_edge("tools", "agent")
    return workflow.compile(checkpointer=checkpointer)


_graph = build_agent_graph(_llm, checkpointer=_checkpointer)


def generate_chat_response(query: str, model: str | None = None, thread_id: str = "default") -> str:
    """Send a user query through the LangGraph agent and return the final reply text."""
    graph = _graph if not model or model == MODEL_NAME else build_agent_graph(ChatOllama(model=model))
    result = graph.invoke(
        {"messages": [("user", query)]},
        config={"configurable": {"thread_id": thread_id}},
    )
    return str(result["messages"][-1].content)


def stream_chat_response(
    query: str, model: str | None = None, thread_id: str = "default"
) -> Iterator[dict[str, Any]]:
    """Stream agent status, tool events, and response tokens from LangGraph."""
    graph = _graph if not model or model == MODEL_NAME else build_agent_graph(ChatOllama(model=model))
    yield {"type": "status", "status": "Thinking..."}

    for mode, data in graph.stream(
        {"messages": [("user", query)]},
        config={"configurable": {"thread_id": thread_id}},
        stream_mode=["messages", "updates"],
    ):
        if mode == "messages":
            chunk, metadata = data
            if metadata.get("langgraph_node") == "agent" and isinstance(chunk, AIMessageChunk):
                if isinstance(chunk.content, str) and chunk.content:
                    yield {"type": "token", "content": chunk.content}
        elif mode == "updates" and isinstance(data, dict):
            if "agent" in data:
                for msg in data["agent"].get("messages", []):
                    for tc in getattr(msg, "tool_calls", None) or []:
                        tool_name = tc.get("name", "tool")
                        status_text = (
                            "Scanning..."
                            if "scan" in tool_name.lower()
                            else f"Running {tool_name}..."
                        )
                        yield {
                            "type": "tool_start",
                            "tool": tool_name,
                            "status": status_text,
                        }
            if "tools" in data:
                for msg in data["tools"].get("messages", []):
                    tool_name = getattr(msg, "name", None) or "tool"
                    yield {"type": "tool_end", "tool": tool_name}

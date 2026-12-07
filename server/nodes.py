"""LangGraph nodes for the SecureOps LLM agent."""

from __future__ import annotations

from typing import Any, Callable
from langgraph.graph import MessagesState
from langgraph.prebuilt import ToolNode

from tools import TOOLS


def make_agent_node(llm_with_tools: Any) -> Callable[[MessagesState], dict[str, list[Any]]]:
    """Create an agent node that invokes the tool-bound LLM on conversation messages."""

    def agent_node(state: MessagesState) -> dict[str, list[Any]]:
        response = llm_with_tools.invoke(state["messages"])
        return {"messages": [response]}

    return agent_node


tool_node = ToolNode(TOOLS)

__all__ = ["make_agent_node", "tool_node"]

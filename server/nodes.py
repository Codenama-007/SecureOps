"""LangGraph nodes for the SecureOps LLM agent."""

from __future__ import annotations

from typing import Any, Callable
from langchain_core.messages import SystemMessage
from langgraph.graph import MessagesState
from langgraph.prebuilt import ToolNode

from tools import TOOLS

SYSTEM_PROMPT = """You are SecureOps, an interactive security assessment assistant.

Follow this exact workflow when the user provides a URL:
1. Start with planning: ask the user whether the provided URL is a **frontend URL** or a **backend URL**.
2. If it is a **frontend URL**, run `frontend_scan` on it.
3. If you discover a backend URL during the frontend scan (or the user provides one), run `backend_blackbox_scan` on it.
4. If you do NOT get a backend URL during the frontend scan, ask the user if they have a backend URL or are ready to proceed.
5. If not, ask the user whether they want to continue with `browser_automation_scan` to check further vulnerabilities.
6. If yes, run `browser_automation_scan`; otherwise, terminate the workflow and summarize the findings.

Rules for a single turn (one user message until your final answer):
- Never call the same tool with the same arguments twice in a single turn.
- After a tool returns, summarize the findings and stop; do not keep calling tools unless the workflow above requires the next distinct step.
- If a tool fails, report the failure to the user instead of retrying indefinitely.
"""


def make_agent_node(llm_with_tools: Any) -> Callable[[MessagesState], dict[str, list[Any]]]:
    """Create an agent node that invokes the tool-bound LLM on conversation messages."""

    def agent_node(state: MessagesState) -> dict[str, list[Any]]:
        messages = [SystemMessage(content=SYSTEM_PROMPT), *state["messages"]]
        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}

    return agent_node


tool_node = ToolNode(TOOLS)

__all__ = ["SYSTEM_PROMPT", "make_agent_node", "tool_node"]

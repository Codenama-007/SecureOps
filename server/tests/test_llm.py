"""Unit tests for LangGraph wiring and checkpointer memory in server/llm.py."""

from unittest.mock import MagicMock

import pytest
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

import llm as llm_module
from nodes import make_agent_node


def test_build_agent_graph_direct_response():
    mock_llm = MagicMock()
    mock_bound = MagicMock()
    mock_bound.invoke.side_effect = [
        AIMessage(content="Hello from SecureOps!"),
        AIMessage(content="I remember you!"),
    ]
    mock_llm.bind_tools.return_value = mock_bound

    graph = llm_module.build_agent_graph(mock_llm, checkpointer=MemorySaver())
    config = llm_module._run_config("test-thread-1")

    result1 = graph.invoke({"messages": [("user", "hi")]}, config=config)
    assert result1["messages"][-1].content == "Hello from SecureOps!"

    result2 = graph.invoke({"messages": [("user", "remember me")]}, config=config)
    assert result2["messages"][-1].content == "I remember you!"

    # Second call should include SystemMessage + user1 + ai1 + user2 (4 messages)
    second_call_messages = mock_bound.invoke.call_args_list[1].args[0]
    assert len(second_call_messages) == 4


def test_run_config_includes_recursion_limit():
    config = llm_module._run_config("thread-a")
    assert config["configurable"]["thread_id"] == "thread-a"
    assert config["recursion_limit"] == llm_module.MAX_AGENT_STEPS
    assert llm_module.MAX_AGENT_STEPS == 12


def test_agent_stops_at_max_agent_steps():
    """A fake LLM that always emits a tool call must stop at MAX_AGENT_STEPS."""

    @tool
    def frontend_scan(url: str) -> str:
        """Scan a frontend URL."""
        return '{"ok": true}'

    call_ids = iter(f"call-{i}" for i in range(1, 100))

    def always_tool_call(*_args, **_kwargs):
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "frontend_scan",
                    "args": {"url": "https://example.com"},
                    "id": next(call_ids),
                    "type": "tool_call",
                }
            ],
        )

    mock_bound = MagicMock()
    mock_bound.invoke.side_effect = always_tool_call

    workflow = StateGraph(MessagesState)
    workflow.add_node("agent", make_agent_node(mock_bound))
    workflow.add_node("tools", ToolNode([frontend_scan]))
    workflow.set_entry_point("agent")
    workflow.add_conditional_edges("agent", tools_condition)
    workflow.add_edge("tools", "agent")
    graph = workflow.compile(checkpointer=MemorySaver())

    with pytest.raises(GraphRecursionError):
        graph.invoke(
            {"messages": [("user", "scan https://example.com")]},
            config=llm_module._run_config("recursion-test"),
        )

    assert mock_bound.invoke.call_count <= llm_module.MAX_AGENT_STEPS


def test_generate_chat_response_maps_recursion_error(monkeypatch):
    class BoomGraph:
        def invoke(self, *_args, **_kwargs):
            raise GraphRecursionError("raw")

    monkeypatch.setattr(llm_module, "_graph", BoomGraph())
    with pytest.raises(GraphRecursionError) as exc_info:
        llm_module.generate_chat_response("scan https://example.com", thread_id="t-rec")
    assert str(exc_info.value) == llm_module.AGENT_RECURSION_DETAIL


def test_stream_chat_response_emits_recursion_error(monkeypatch):
    class BoomGraph:
        def stream(self, *_args, **_kwargs):
            raise GraphRecursionError("raw")
            yield  # pragma: no cover — make this a generator

    monkeypatch.setattr(llm_module, "_graph", BoomGraph())
    events = list(llm_module.stream_chat_response("scan https://example.com", thread_id="t-rec"))
    assert events[0] == {"type": "status", "status": "Thinking..."}
    assert events[-1] == {"type": "error", "detail": llm_module.AGENT_RECURSION_DETAIL}

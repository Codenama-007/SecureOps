"""Unit tests for LangGraph wiring and checkpointer memory in server/llm.py."""

from unittest.mock import MagicMock
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import MemorySaver

import llm as llm_module


def test_build_agent_graph_direct_response():
    mock_llm = MagicMock()
    mock_bound = MagicMock()
    mock_bound.invoke.side_effect = [
        AIMessage(content="Hello from SecureOps!"),
        AIMessage(content="I remember you!"),
    ]
    mock_llm.bind_tools.return_value = mock_bound

    graph = llm_module.build_agent_graph(mock_llm, checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "test-thread-1"}}

    result1 = graph.invoke({"messages": [("user", "hi")]}, config=config)
    assert result1["messages"][-1].content == "Hello from SecureOps!"

    result2 = graph.invoke({"messages": [("user", "remember me")]}, config=config)
    assert result2["messages"][-1].content == "I remember you!"

    # Second call should include SystemMessage + user1 + ai1 + user2 (4 messages)
    second_call_messages = mock_bound.invoke.call_args_list[1].args[0]
    assert len(second_call_messages) == 4

"""Unit tests for LangGraph wiring in server/llm.py."""

from unittest.mock import MagicMock
from langchain_core.messages import AIMessage

import llm as llm_module


def test_build_agent_graph_direct_response():
    mock_llm = MagicMock()
    mock_bound = MagicMock()
    mock_bound.invoke.return_value = AIMessage(content="Hello from SecureOps!")
    mock_llm.bind_tools.return_value = mock_bound

    graph = llm_module.build_agent_graph(mock_llm)
    result = graph.invoke({"messages": [("user", "hi")]})

    assert result["messages"][-1].content == "Hello from SecureOps!"
    mock_llm.bind_tools.assert_called_once()
    mock_bound.invoke.assert_called_once()

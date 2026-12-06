"""Local LLM integration using LangChain Ollama."""

from langchain_ollama import ChatOllama

MODEL_NAME = "llama3.2:3b"

_llm = ChatOllama(model=MODEL_NAME)


def generate_chat_response(query: str, model: str | None = None) -> str:
    """Send a user query to the local Ollama model and return the reply text."""
    llm = _llm if not model or model == MODEL_NAME else ChatOllama(model=model)
    response = llm.invoke(query)
    return str(response.content)

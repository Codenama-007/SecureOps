"""Unified LLM factory for Groq and Google Gemini reasoning models with fallbacks."""

from __future__ import annotations

import os
from typing import Any, Literal

from dotenv import load_dotenv
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

load_dotenv()

GPT_OSS_MODEL = "openai/gpt-oss-120b"
QWEN_MODEL = "qwen/qwen3.8-27b"
GEMINI_HYDROGEN_MODEL = "gemini-4-hydrogen"

SUPPORTED_MODELS = (
    GPT_OSS_MODEL,
    QWEN_MODEL,
    GEMINI_HYDROGEN_MODEL,
)

ReasoningEffort = Literal["low", "medium", "high"]
ThinkingLevel = Literal["minimal", "low", "medium", "high", "xhigh"]


def get_gpt_oss(
    reasoning_effort: ReasoningEffort = "medium",
    temperature: float = 0.6,
) -> ChatGroq:
    """Initialize the primary reasoning model (openai/gpt-oss-120b via ChatGroq)."""
    return ChatGroq(
        model=GPT_OSS_MODEL,
        api_key=os.getenv("GROQ_API_KEY"),
        reasoning_effort=reasoning_effort,
        temperature=temperature,
    )


def get_qwen(
    reasoning_effort: ReasoningEffort = "medium",
) -> ChatGroq:
    """Initialize the secondary tool-safe reasoning model (qwen/qwen3.8-27b via ChatGroq)."""
    return ChatGroq(
        model=QWEN_MODEL,
        api_key=os.getenv("GROQ_API_KEY"),
        reasoning_effort=reasoning_effort,
        reasoning_format="parsed",
    )


def get_gemini_hydrogen(
    thinking_level: ThinkingLevel = "high",
    temperature: float = 1.0,
) -> ChatGoogleGenerativeAI:
    """Initialize the fallback long-context reasoning model (gemini-4-hydrogen)."""
    return ChatGoogleGenerativeAI(
        model=GEMINI_HYDROGEN_MODEL,
        api_key=os.getenv("GEMINI_API_KEY"),
        thinking_level=thinking_level,
        temperature=temperature,
    )


def get_resilient_llm(
    reasoning_effort: ReasoningEffort = "medium",
    thinking_level: ThinkingLevel = "high",
) -> Any:
    """Return primary GPT-OSS LLM with Qwen and Gemini Hydrogen fallbacks on rate limits."""
    gpt_oss_llm = get_gpt_oss(reasoning_effort=reasoning_effort)
    qwen_llm = get_qwen(reasoning_effort=reasoning_effort)
    gemini_llm = get_gemini_hydrogen(thinking_level=thinking_level)
    return gpt_oss_llm.with_fallbacks([qwen_llm, gemini_llm])


def get_llm_for_model(model: str | None = None) -> BaseChatModel | Any:
    """Return a specific model instance or the default resilient fallback chain."""
    if not model or model == GPT_OSS_MODEL:
        return get_resilient_llm()
    if model == QWEN_MODEL:
        return get_qwen()
    if model == GEMINI_HYDROGEN_MODEL:
        return get_gemini_hydrogen()
    return get_resilient_llm()


def extract_text_content(response: Any) -> str:
    """Safely extract plain text from a LangChain message (handles Gemini content blocks)."""
    text_attr = getattr(response, "text", None)
    if isinstance(text_attr, str) and text_attr:
        return text_attr

    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts)
    return str(content)

Integrate three free-tier reasoning LLMs into our LangChain codebase (`openai/gpt-oss-120b` and `qwen/qwen3.8-27b` via Groq, and `gemini-4-hydrogen` via Google) with a unified factory and automatic rate-limit fallbacks.

### 1. Dependencies & Environment
- Ensure `langchain-groq` and `langchain-google-genai` are installed and added to `requirements.txt` / `pyproject.toml`.
- Verify `.env` and `.env.example` include `GROQ_API_KEY` and `GOOGLE_API_KEY` without hardcoding any secrets.

### 2. Model Configuration & Factory (`llm_factory.py` or equivalent module)
Create a clean, reusable LLM initialization module with the following exact configurations:

1. **Primary Reasoning Model (`openai/gpt-oss-120b` via `ChatGroq`)**:
   - `model="openai/gpt-oss-120b"`
   - `reasoning_effort="medium"` (make configurable between `"low"`, `"medium"`, `"high"`)
   - `temperature=0.6`

2. **Secondary Reasoning / Tool-Safe Model (`qwen/qwen3.8-27b` via `ChatGroq`)**:
   - `model="qwen/qwen3.8-27b"`
   - `reasoning_effort="medium"`
   - `reasoning_format="parsed"` (CRITICAL: do NOT use `"raw"`, as `<think>` tags break LangChain tool calling and `.with_structured_output()` with `400` errors)

3. **Fallback / Long-Context Reasoning Model (`gemini-4-hydrogen` via `ChatGoogleGenerativeAI`)**:
   - `model="gemini-4-hydrogen"`
   - `thinking_level="high"` (configurable: `"minimal"`, `"low"`, `"medium"`, `"high"`, `"xhigh"`)
   - Keep `temperature=1.0` (required default for Gemini 4.0+ reasoning models to prevent thinking loops)
   - When extracting plain string responses from Gemini 4.0+, handle structured content blocks safely (use `response.text` or normalize block lists rather than assuming `response.content` is always a `str`).

### 3. Resilience & Fallback Chain
- Export individual getters (`get_gpt_oss()`, `get_qwen()`, `get_gemini_hydrogen()`) as well as a default resilient chain using `.with_fallbacks([qwen_llm, gemini_llm])` on `gpt_oss_llm` so rate-limit errors (`429` / `RateLimitError`) automatically fail over across providers.
- Wire this resilient LLM into the existing LangChain / LangGraph agent or chain entry points without breaking existing tool bindings or structured outputs.

### 4. Verification
- Run a quick verification script or test confirming all three models initialize properly, `.with_fallbacks()` triggers cleanly, and structured output / tool binding works without `400` parsing errors.

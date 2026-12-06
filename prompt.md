## Task: Upgrade the Existing Message Composer with Local Ollama Model Selection

You are working with an existing React/Next.js application.

Your task is to modify the existing `MessageComposer` component to support optional local AI model selection through Ollama.

### 1. Existing Component

The current component is located in the existing codebase and has:

- A textarea for entering messages.
- A Send button.
- Enter-to-submit functionality.
- Shift + Enter for a new line.
- A maximum input length of 4000 characters.

Use the existing component as your foundation. Do not unnecessarily rewrite its structure.

### 2. Model Provider — Ollama Only

For now, the application must exclusively support locally running models through **Ollama**.

Do not introduce:
- OpenAI
- Anthropic / Claude
- Groq
- Gemini
- Any cloud-based model provider
- API key configuration for external providers

Ollama is the only model runtime.

### 3. Dynamic Local Model Discovery

Do not hardcode model names.

Fetch the available models dynamically from the locally running Ollama instance using:

`GET http://localhost:11434/api/tags`

Display the installed models in a dropdown selector.

Requirements:
- Show all locally installed Ollama models.
- Display model names clearly.
- Allow users to switch between installed models.
- Handle an empty model list gracefully.
- Handle Ollama being unavailable or disconnected.
- Show an appropriate loading state while fetching models.
- Provide a way to refresh the model list.
- Never display models that are not actually installed locally.

Use a configurable Ollama base URL rather than scattering hardcoded URLs throughout the application.

### 4. Composer UI

The final composer should contain only:

- Message textarea.
- Optional Ollama model selector.
- Send button.

**Model selector placement:** Inside the composer, beside the Send button.

The model selector must be optional. Users should be able to type and submit messages without manually opening or interacting with the selector.

Remove completely:
- File attachment button.
- Plus icon.
- File upload functionality.
- Hidden file input.
- Microphone button.
- Voice recording functionality.
- Plan / Ask / Build mode selector.
- Cloud provider selector.

Do not introduce any additional toolbar icons or controls.

### 5. Ollama Integration

Connect the selected local model to Ollama's chat API:

`POST http://localhost:11434/api/chat`

The request should use the selected model and the conversation messages.

Ensure:
- The selected model is used for inference.
- The response is handled correctly.
- Loading and error states are implemented.
- The
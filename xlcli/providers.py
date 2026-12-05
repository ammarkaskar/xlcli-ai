"""Connect XLCLI to the user's selected inference service."""

import os
from json import JSONDecodeError

import httpx

from .provider_config import read_config

# Model overrides let users choose models available to their own accounts.
PROVIDERS = {
    "chatgpt": ("ChatGPT plan (browser sign in)", None, None),
    "openai": ("OpenAI API", "OPENAI_API_KEY", "gpt-4.1-mini"),
    "claude": ("Claude API", "ANTHROPIC_API_KEY", None),
    "gemini": ("Gemini API", "GEMINI_API_KEY", None),
    "groq": ("Groq API (free tier available)", "GROQ_API_KEY", "openai/gpt-oss-20b"),
    "ollama": ("Ollama (local, no key)", None, None),
}

CHAT_URLS = {
    "openai": "https://api.openai.com/v1/chat/completions",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "ollama": "http://127.0.0.1:11434/v1/chat/completions",
}


def resolve_provider(provider=None, model=None, api_key=None):
    config = read_config()
    if api_key and provider not in (None, "groq"):
        raise ValueError("The legacy --api-key option applies to Groq only. Use the provider environment variable.")
    provider = provider or ("groq" if api_key else None) or os.getenv("XLCLI_PROVIDER") or config.get("provider")
    if not provider:
        if os.getenv("GROQ_API_KEY"):
            provider = "groq"
        else:
            raise ValueError("Choose an AI provider with 'xlcli provider setup'.")
    if provider not in PROVIDERS:
        raise ValueError("Unknown AI provider. See 'xlcli provider list'.")
    label, key_var, default = PROVIDERS[provider]
    saved_model = config.get("model") if config.get("provider") == provider else None
    model = model or os.getenv("XLCLI_MODEL") or saved_model or default
    if not isinstance(model, str) or not model.strip():
        raise ValueError(f"Choose a model for {label} with --model or 'xlcli provider setup'.")
    key = (api_key or os.getenv(key_var)) if key_var else None
    if key_var and not key:
        raise ValueError(f"Set {key_var} to connect to {label}.")
    return provider, model.strip(), key


def complete(provider, model, key, system, prompt):
    label = PROVIDERS[provider][0]
    try:
        if provider == "chatgpt":
            from .chatgpt import complete_with_plan

            return complete_with_plan(model, system, prompt)

        if provider == "claude":
            response = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                json={"model": model, "max_tokens": 1024, "system": system,
                      "messages": [{"role": "user", "content": prompt}]},
                timeout=120,
            )
            response.raise_for_status()
            payload = response.json()
            finish = payload["stop_reason"]
            content = "\n".join(block["text"] for block in payload["content"]
                                if block["type"] == "text")
        else:
            response = httpx.post(
                CHAT_URLS[provider],
                headers={"Authorization": f"Bearer {key}"} if key else {},
                json={"model": model, "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ]},
                timeout=120,
                # Local inference should not use proxy settings.
                trust_env=provider != "ollama",
            )
            response.raise_for_status()
            choices = response.json()["choices"]
            finish = choices[0]["finish_reason"] if choices else None
            content = choices[0]["message"].get("content") if choices else None
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        raise ValueError(f"{label} returned HTTP {status}. Check access and the model name.") from None
    except httpx.RequestError:
        raise ValueError(f"Could not connect to {label}. Check that the service is available.") from None
    except (KeyError, TypeError, IndexError, AttributeError, JSONDecodeError):
        raise ValueError(f"{label} returned an unreadable response.") from None

    if finish in {"length", "max_tokens"}:
        raise ValueError(f"{label} returned incomplete SQL. Try a simpler question.")
    if not isinstance(content, str) or not content.strip():
        raise ValueError(f"{label} returned no SQL. Try rephrasing your question.")
    return content.strip()

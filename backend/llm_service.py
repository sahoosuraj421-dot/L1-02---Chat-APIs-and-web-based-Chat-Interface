import json
import os
from pathlib import Path
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
load_dotenv()

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_FALLBACK_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
)
DEFAULT_HF_MODEL = "Qwen/Qwen2.5-7B-Instruct"


class LLMConfigurationError(RuntimeError):
    """Raised when required LLM configuration is missing or invalid."""


class LLMProviderError(RuntimeError):
    """Raised when the upstream LLM provider rejects or fails a request."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _get_env_secret(name: str, placeholder: str) -> str | None:
    value = (os.getenv(name) or "").strip()
    return None if not value or value == placeholder else value


def _build_gemini_payload(messages: list[dict[str, str]], model: str) -> dict:
    system_parts = [{"text": m["content"]} for m in messages if m["role"] == "system"]
    contents = [
        {
            "role": "model" if m["role"] == "assistant" else "user",
            "parts": [{"text": m["content"]}],
        }
        for m in messages
        if m["role"] != "system"
    ]

    gen_config: dict = {"temperature": 0.7, "maxOutputTokens": 1024}
    lower_model = model.lower()
    if "gemini-2.5" in lower_model:
        gen_config["thinkingConfig"] = {"thinkingBudget": 0}
    elif "gemini-2." not in lower_model:
        gen_config["thinkingConfig"] = {"thinkingLevel": "low"}

    payload: dict = {"contents": contents, "generationConfig": gen_config}
    if system_parts:
        payload["system_instruction"] = {"parts": system_parts}
    return payload


def _post_gemini(model: str, payload: dict, api_key: str) -> dict:
    url = f"{GEMINI_API_BASE}/{urllib_parse.quote(model, safe='-._')}:generateContent"
    req = urllib_request.Request(
        url=url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    with urllib_request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _parse_gemini_text(data: dict) -> str:
    block_reason = (data.get("promptFeedback") or {}).get("blockReason")
    if block_reason:
        raise LLMProviderError(400, f"Prompt was blocked by Gemini ({block_reason}).")

    candidates = data.get("candidates") or []
    if not candidates:
        raise ValueError("Gemini returned no completion candidates.")

    first = candidates[0]
    parts = (first.get("content") or {}).get("parts") or []
    text = "".join(part.get("text", "") for part in parts).strip()
    if not text:
        finish_reason = first.get("finishReason")
        if finish_reason and finish_reason != "STOP":
            raise LLMProviderError(400, f"Response stopped by Gemini ({finish_reason}).")
        raise ValueError("Gemini returned an empty response.")
    return text


def _call_gemini(messages: list[dict[str, str]]) -> str:
    api_key = _get_env_secret("GEMINI_API_KEY", "your_gemini_api_key_here")
    if not api_key:
        raise LLMConfigurationError("GEMINI_API_KEY is not configured in backend/.env.")

    primary_model = (os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()
    models_to_try = [primary_model] + [m for m in GEMINI_FALLBACK_MODELS if m != primary_model]

    last_error: LLMProviderError | None = None
    for model in models_to_try:
        payload = _build_gemini_payload(messages, model)
        try:
            data = _post_gemini(model, payload, api_key)
            return _parse_gemini_text(data)
        except TimeoutError:
            last_error = LLMProviderError(504, "Gemini request timed out. Please try again.")
            continue
        except urllib_error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            err_msg = ""
            try:
                err_msg = json.loads(raw).get("error", {}).get("message", "")
            except ValueError:
                pass

            if exc.code in (401, 403) or "API_KEY_INVALID" in raw or "API key not valid" in err_msg:
                raise LLMProviderError(502, "Invalid Gemini API key. Check GEMINI_API_KEY in backend/.env.") from exc
            if exc.code == 429:
                raise LLMProviderError(429, "Gemini free-tier rate limit reached. Please wait and try again.") from exc
            if exc.code == 400 and "thinking" in err_msg.lower() and "thinkingConfig" in payload["generationConfig"]:
                payload["generationConfig"].pop("thinkingConfig", None)
                try:
                    data = _post_gemini(model, payload, api_key)
                    return _parse_gemini_text(data)
                except (TimeoutError, urllib_error.HTTPError, urllib_error.URLError):
                    pass
            if exc.code in (404, 503):
                last_error = LLMProviderError(
                    exc.code if exc.code == 503 else 400,
                    err_msg[:300] if err_msg else f"Gemini model '{model}' is currently unavailable.",
                )
                continue
            raise LLMProviderError(
                502,
                err_msg[:300] if err_msg else "Upstream Gemini API error. Check backend/chatbot.log.",
            ) from exc
        except urllib_error.URLError as exc:
            raise LLMProviderError(502, "Unable to reach the Gemini API.") from exc

    raise last_error or LLMProviderError(503, "Gemini models are temporarily busy. Please try again.")


def _call_huggingface(messages: list[dict[str, str]]) -> str:
    from huggingface_hub import InferenceClient
    from huggingface_hub.errors import HfHubHTTPError, InferenceTimeoutError

    api_key = _get_env_secret("HUGGINGFACE_API_KEY", "your_huggingface_api_key_here")
    if not api_key:
        raise LLMConfigurationError("HUGGINGFACE_API_KEY is not configured in backend/.env.")

    model = (os.getenv("MODEL_NAME") or DEFAULT_HF_MODEL).strip()
    provider = (os.getenv("HF_PROVIDER") or "auto").strip()
    client = InferenceClient(api_key=api_key, provider=provider, timeout=60)

    try:
        response = client.chat_completion(
            messages=messages, model=model, max_tokens=512, temperature=0.7
        )
    except InferenceTimeoutError as exc:
        raise LLMProviderError(504, "Hugging Face request timed out.") from exc
    except HfHubHTTPError as exc:
        status = exc.response.status_code if exc.response is not None else 502
        if status in (401, 403):
            raise LLMProviderError(
                502,
                "Invalid or unauthorized Hugging Face API key. Check HUGGINGFACE_API_KEY in backend/.env.",
            ) from exc
        if "model_not_supported" in str(exc) or "not supported by any provider" in str(exc):
            raise LLMProviderError(
                400,
                f"Model '{model}' is not supported by your Hugging Face providers. Switch to LLM_PROVIDER=gemini or update MODEL_NAME.",
            ) from exc
        raise LLMProviderError(status if status in (402, 429, 503) else 502, "Hugging Face API error. Check backend/chatbot.log.") from exc

    content = (response.choices[0].message.content if response.choices else None) or ""
    if not content.strip():
        raise ValueError("Hugging Face returned an empty response.")
    return content.strip()


def generate_answer(messages: list[dict[str, str]]) -> str:
    """Generate an assistant reply using Gemini (default) or Hugging Face."""
    provider = (os.getenv("LLM_PROVIDER") or "auto").strip().lower()
    if provider == "huggingface":
        return _call_huggingface(messages)
    if provider in ("gemini", "auto", ""):
        if provider == "gemini" or _get_env_secret("GEMINI_API_KEY", "your_gemini_api_key_here"):
            return _call_gemini(messages)
        if _get_env_secret("HUGGINGFACE_API_KEY", "your_huggingface_api_key_here"):
            return _call_huggingface(messages)
        raise LLMConfigurationError("GEMINI_API_KEY is not configured in backend/.env.")
    raise LLMConfigurationError(f"Unsupported LLM_PROVIDER '{provider}'. Use 'gemini' or 'huggingface'.")

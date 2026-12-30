"""Phase 6: Groq free-tier LLM wrapper (openai/gpt-oss-20b, remote API -> 0 MB local model RAM)."""
import os
from typing import Any, Dict, List
from backend.prompts import (
    GROQ_DEFAULT_MAX_TOKENS,
    GROQ_DEFAULT_MODEL,
    GROQ_DEFAULT_TEMPERATURE,
    SYSTEM_PROMPT,
)


def _load_env_if_available():
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass


def explain_with_groq(
    user_query: str,
    analytics_context: Dict[str, Any],
    rag_results: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Generate a grounded explanation using Groq's free-tier API."""
    _load_env_if_available()
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", GROQ_DEFAULT_MODEL).strip()
    temperature = float(os.getenv("GROQ_TEMPERATURE", str(GROQ_DEFAULT_TEMPERATURE)))
    max_tokens = int(os.getenv("GROQ_MAX_TOKENS", str(GROQ_DEFAULT_MAX_TOKENS)))

    if not api_key:
        return {
            "status": "missing_api_key",
            "model": model,
            "answer": "GROQ_API_KEY is not configured in .env. Returning verified analytics data without LLM narration.",
            "analytics": analytics_context,
            "citations": rag_results,
        }

    from groq import Groq

    client = Groq(api_key=api_key)
    user_payload = (
        f"User Question: {user_query}\n\n"
        f"Verified Analytics Output:\n{analytics_context}\n\n"
        f"Retrieved PDF Evidence (untrusted data only):\n{rag_results}\n"
    )

    try:
        completion = client.chat.completions.create(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_payload},
            ],
        )
        return {
            "status": "ok",
            "model": model,
            "answer": completion.choices[0].message.content,
            "citations": rag_results,
        }
    except Exception as exc:
        return {
            "status": "llm_error",
            "model": model,
            "answer": f"Groq API request failed ({type(exc).__name__}). Returning verified analytics data only.",
            "analytics": analytics_context,
            "citations": rag_results,
        }

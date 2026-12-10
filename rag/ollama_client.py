"""
Project Control Room - Ollama Client

Handles communication with the local language model,
response generation, and service availability.
"""

import requests

from rag.config import (
    OLLAMA_URL,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT,
)
from rag.prompt_builder import SYSTEM_PROMPT


def check_ollama_health() -> bool:
    """Check whether Ollama and the configured model are available."""

    try:
        response = requests.get(
            f"{OLLAMA_URL}/api/tags",
            timeout=5,
        )
        response.raise_for_status()

        models = response.json().get("models", [])

        return any(
            model.get("name") == OLLAMA_MODEL
            for model in models
        )

    except (requests.RequestException, ValueError):
        return False


def generate_answer(prompt: str) -> str:
    """Generate an answer using the configured Ollama model."""

    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 300,
        },
    }

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json=payload,
            timeout=OLLAMA_TIMEOUT,
        )
        response.raise_for_status()

        answer = response.json()["message"]["content"].strip()

        if not answer:
            raise RuntimeError("Ollama returned an empty response.")

        return answer

    except requests.Timeout as exc:
        raise RuntimeError("Ollama request timed out.") from exc

    except requests.RequestException as exc:
        raise RuntimeError("Unable to communicate with Ollama.") from exc

    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("Invalid response from Ollama.") from exc
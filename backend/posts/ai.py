import json

import requests

OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_MODEL = "qwen2.5:7b-instruct"


def _generate(prompt: str, model: str) -> str:
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": model,
            "prompt": prompt,
            "stream": True,
            "options": {"num_ctx": 4096, "num_predict": 300},
        },
        timeout=180,
        stream=True,
    )
    response.raise_for_status()

    full_text = ""
    for line in response.iter_lines():
        if not line:
            continue
        chunk = json.loads(line)
        full_text += chunk.get("response", "")
        if chunk.get("done"):
            break

    return full_text.strip()


def tweak_post(text: str, instruction: str, model: str = DEFAULT_MODEL) -> str:
    prompt = f"""You are helpful agent for editing a social media post based on an instruction without taking away the meaning of the original post and the original language or breaking down the original post so much so that the edited post looks totally different from the original unless explicitly asked

Instruction: {instruction}

Original post:
---
{text}
---

Return ONLY the revised post text. No preamble, no explanation, no quotation marks around it."""
    return _generate(prompt, model)


def write_post(brief: str, model: str = DEFAULT_MODEL) -> str:
    prompt = f"""You are writing a social media post for LinkedIn from a short brief.
Write in the first person and in the same language as the brief.
Be accurate: do not invent facts, numbers, names or achievements that are not in the brief.

Brief: {brief}

Return ONLY the post text. No preamble, no explanation, no quotation marks around it."""
    return _generate(prompt, model)
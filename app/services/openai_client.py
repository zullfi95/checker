import json
import base64
from openai import AsyncOpenAI
from app.config import settings


_client: AsyncOpenAI | None = None


def get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(api_key=settings.openai_api_key)
    return _client


async def chat(model: str, messages: list[dict], max_tokens: int = 2048, json_mode: bool = False) -> str:
    client = get_client()
    kwargs = dict(model=model, messages=messages, max_tokens=max_tokens, temperature=0)
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    resp = await client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content


async def vision(image_bytes: bytes, prompt: str, max_tokens: int = 4096) -> str:
    client = get_client()
    b64 = base64.b64encode(image_bytes).decode()
    resp = await client.chat.completions.create(
        model=settings.openai_model,
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}", "detail": "high"}},
            ],
        }],
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content


async def chat_json(model: str, messages: list[dict], max_tokens: int = 3000) -> dict:
    raw = await chat(model, messages, max_tokens, json_mode=True)
    return json.loads(raw)

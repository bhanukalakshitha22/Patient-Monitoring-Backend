from functools import lru_cache

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.core.config import get_settings


@lru_cache
def get_client() -> genai.Client:
    return genai.Client(api_key=get_settings().gemini_api_key)


async def generate_structured(
    *,
    file_bytes: bytes,
    mime_type: str,
    prompt: str,
    response_schema: type[BaseModel],
) -> BaseModel:
    """Send a file + prompt to Gemini and parse the response into response_schema.

    Kept as a thin, isolated wrapper so tests can monkeypatch this function
    instead of hitting the real Gemini API.
    """
    settings = get_settings()
    client = get_client()

    response = await client.aio.models.generate_content(
        model=settings.gemini_model,
        contents=[
            types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=response_schema,
        ),
    )

    parsed = response.parsed
    if parsed is None:
        raise ValueError("Gemini did not return a response matching the expected schema")
    return parsed

from google.genai import types

from app.core.config import get_settings
from app.services.extraction.gemini_client import get_client

_TOOL_DECLARATIONS = [
    types.FunctionDeclaration(
        name="read_report",
        description=(
            "Look up the patient's latest report of each type (discharge summary, "
            "prescription, blood report, scan) for context."
        ),
        parametersJsonSchema={"type": "object", "properties": {}, "required": []},
    ),
    types.FunctionDeclaration(
        name="send_message",
        description="Send a chat message to the patient. Always call this to actually speak to the patient.",
        parametersJsonSchema={
            "type": "object",
            "properties": {"content": {"type": "string", "description": "Message text for the patient"}},
            "required": ["content"],
        },
    ),
    types.FunctionDeclaration(
        name="check_rules",
        description=(
            "Run structured answers gathered from the patient (e.g. pain_level, fever_c, "
            "breathing_difficulty) through the doctor-approved rules to decide urgency."
        ),
        parametersJsonSchema={
            "type": "object",
            "properties": {
                "answers": {
                    "type": "object",
                    "description": "Structured symptom/vital answers as field: value pairs",
                }
            },
            "required": ["answers"],
        },
    ),
    types.FunctionDeclaration(
        name="flag_urgent",
        description="Mark this conversation/patient as urgent for staff attention.",
        parametersJsonSchema={
            "type": "object",
            "properties": {"reason": {"type": "string"}},
            "required": ["reason"],
        },
    ),
    types.FunctionDeclaration(
        name="request_bed",
        description=(
            "Request a hospital bed for the patient. This pauses the conversation until a doctor approves."
        ),
        parametersJsonSchema={
            "type": "object",
            "properties": {"reason": {"type": "string"}},
            "required": ["reason"],
        },
    ),
    types.FunctionDeclaration(
        name="alert_nurse",
        description="Notify nursing staff about the patient.",
        parametersJsonSchema={
            "type": "object",
            "properties": {"message": {"type": "string"}},
            "required": ["message"],
        },
    ),
    types.FunctionDeclaration(
        name="web_search",
        description=(
            "Search the web for general medical/health information that isn't in the patient's own "
            "report — e.g. typical healing timelines for a diagnosis, general information about a "
            "condition or procedure. Use this instead of just deferring to 'ask your doctor' when the "
            "patient asks a general knowledge question you can look up. Never use this to look up "
            "anything about the specific patient themselves — only general medical knowledge."
        ),
        parametersJsonSchema={
            "type": "object",
            "properties": {"query": {"type": "string", "description": "A concise web search query"}},
            "required": ["query"],
        },
    ),
]

_TOOLS = [types.Tool(function_declarations=_TOOL_DECLARATIONS)]


async def decide_next_action(
    *, contents: list[dict], system_instruction: str
) -> types.FunctionCall | None:
    """Ask Gemini which tool to call next given the conversation so far.

    Kept as a thin, isolated wrapper so tests can monkeypatch this function
    instead of hitting the real Gemini API (mirrors gemini_client.generate_structured).
    """
    settings = get_settings()
    client = get_client()

    response = await client.aio.models.generate_content(
        model=settings.gemini_model,
        contents=contents,
        config=types.GenerateContentConfig(
            tools=_TOOLS,
            system_instruction=system_instruction,
        ),
    )

    candidate = response.candidates[0] if response.candidates else None
    if candidate is None or candidate.content is None:
        return None
    for part in candidate.content.parts or []:
        if part.function_call is not None:
            return part.function_call
    return None

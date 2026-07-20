from typing import Any, Literal, TypedDict


class PendingAction(TypedDict):
    name: str
    args: dict[str, Any]


class AgentState(TypedDict):
    patient_id: str
    conversation_id: str
    report_context: dict[str, Any] | None
    # Plain JSON-serializable Gemini "Content" turns (role + parts dicts), not SDK objects —
    # LangGraph checkpoints this state, and google.genai.types objects aren't msgpack-registered.
    contents: list[dict[str, Any]]
    urgency: Literal["stable", "urgent"]
    turn_count: int
    pending_action: PendingAction | None

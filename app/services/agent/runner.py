import uuid
from typing import Any

from langgraph.types import Command

from app.services.agent.checkpointer import get_graph
from app.services.agent.state import AgentState


def _config(conversation_id: uuid.UUID) -> dict[str, Any]:
    return {"configurable": {"thread_id": str(conversation_id)}}


async def start_conversation(*, conversation_id: uuid.UUID, patient_id: uuid.UUID) -> None:
    initial_state: AgentState = {
        "patient_id": str(patient_id),
        "conversation_id": str(conversation_id),
        "report_context": None,
        "contents": [],
        "urgency": "stable",
        "turn_count": 0,
        "pending_action": None,
    }
    graph = await get_graph()
    await graph.ainvoke(initial_state, config=_config(conversation_id))


async def submit_patient_reply(*, conversation_id: uuid.UUID, text: str) -> None:
    graph = await get_graph()
    await graph.ainvoke(Command(resume=text), config=_config(conversation_id))


async def resume_bed_decision(
    *, conversation_id: uuid.UUID, approved: bool, bed_request_id: uuid.UUID
) -> None:
    graph = await get_graph()
    await graph.ainvoke(
        Command(resume={"approved": approved, "bed_request_id": str(bed_request_id)}),
        config=_config(conversation_id),
    )

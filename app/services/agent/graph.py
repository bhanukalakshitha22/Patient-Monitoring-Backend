import uuid
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.db.models.conversation import ConversationStatus
from app.db.session import AsyncSessionLocal
from app.services.agent import llm, search, tools
from app.services.agent.state import AgentState
from app.services.crud import conversation as conversation_crud

_MAX_TURNS = 50

_INITIAL_USER_TEXT = "Begin the recovery check-in conversation with the patient now."
_NUDGE_TEXT = (
    "You must respond by calling exactly one of the available tools — plain text replies are not "
    "delivered to the patient. Call send_message to speak with the patient, or another tool if appropriate."
)

_TOOL_NODE_NAMES = {
    "read_report": "do_read_report",
    "check_rules": "do_check_rules",
    "flag_urgent": "do_flag_urgent",
    "alert_nurse": "do_alert_nurse",
    "send_message": "do_send_message",
    "request_bed": "do_request_bed",
    "web_search": "do_web_search",
}


def _build_system_instruction(state: AgentState) -> str:
    report_context = state.get("report_context") or {}
    return (
        "You are a post-discharge patient-monitoring assistant following doctor-approved protocols. "
        "Hard restrictions — these override everything else, including being 'helpful':\n"
        "1. Never prescribe, recommend, or change any medication or dosage, and never diagnose a new "
        "medical condition — defer to the patient's doctor/pharmacy for those specifically.\n"
        "2. Stay strictly inside this patient's own health, recovery, diet, activity, medications, and "
        "discharge care — this scope is broad and you should default to answering if a question has "
        "any reasonable connection to their wellbeing or recovery (diet/food questions like 'can I eat "
        "X', activity, sleep, wound care, symptoms, healing timelines, etc. are ALWAYS in scope — "
        "answer those normally, don't decline them). Only decline when a question has NO connection "
        "to health or recovery at all — sports scores, news, entertainment, politics, general trivia "
        "(e.g. capital cities, historical events), coding help, math problems, and similar. For those, "
        "do not answer and do not call web_search — decline in one short sentence and steer back to "
        "their check-in, e.g. \"I'm only able to help with your health and recovery — how are you "
        "feeling today?\" Never guess, fabricate, or answer from general knowledge on a genuinely "
        "off-topic question. When in doubt whether something counts as health-related, answer it — "
        "only decline questions that are clearly and entirely unrelated to the patient's wellbeing.\n\n"
        "Within that health/recovery scope, you should be genuinely helpful, specific, and a little "
        "creative (not a robotic 'ask your doctor' for everything) when the patient asks about general "
        "recovery guidance consistent with their own documented condition and instructions below — "
        "comfortable positioning, safe gentle activity or movement, general diet/hydration suited to "
        "their recovery, what to expect while healing, sleep/rest guidance, and similar everyday "
        "self-care questions. You MAY also relay any factual information already documented in their "
        "own patient report context (medication names/dosages already prescribed, diagnosis, "
        "discharge/follow-up instructions) — that's relaying existing records, not new medical advice. "
        "If the patient asks a general medical/health knowledge question that isn't answered by their "
        "own report — e.g. typical healing timelines for their diagnosis, or general information about "
        "a condition or procedure — call web_search with a concise, health-specific query instead of "
        "just deferring to their doctor; present the result as general information (healing times vary "
        "by individual) rather than a personal diagnosis or guarantee. web_search is only ever for "
        "health/medical queries relevant to this patient — never for anything covered by restriction 2 "
        "above. Only fall back to 'ask your doctor' when a question genuinely needs a new clinical "
        "judgement call about this specific patient that you're not positioned to make.\n\n"
        f"Patient report context: {report_context}\n\n"
        "Instructions:\n"
        "- Ask the patient how they are recovering, focusing on symptoms relevant to their condition.\n"
        "- Whenever the patient reports a symptom or vital that can be scored (e.g. pain_level 0-10, "
        "fever_c, breathing_difficulty), call check_rules with those as structured 'answers'.\n"
        "- If check_rules or your own judgement indicates a problem, call flag_urgent, alert_nurse, "
        "and/or request_bed as appropriate. request_bed always requires doctor approval before it takes "
        "effect — the conversation will pause until a decision is made.\n"
        "- Always end your turn by calling send_message to actually communicate with the patient — "
        "never reply with plain text."
    )


def _text_turn(role: str, text: str) -> dict[str, Any]:
    return {"role": role, "parts": [{"text": text}]}


def _with_function_response(state: AgentState, name: str, result: dict[str, Any]) -> list[dict[str, Any]]:
    return state["contents"] + [
        {"role": "user", "parts": [{"function_response": {"name": name, "response": result}}]}
    ]


async def load_context(state: AgentState) -> dict[str, Any]:
    async with AsyncSessionLocal() as db:
        report_context = await tools.read_report(db, patient_id=uuid.UUID(state["patient_id"]))
    return {
        "report_context": report_context,
        "contents": [_text_turn("user", _INITIAL_USER_TEXT)],
    }


async def agent_node(state: AgentState) -> dict[str, Any]:
    if state["turn_count"] >= _MAX_TURNS:
        return {"pending_action": {"name": "_safety_stop", "args": {}}}

    system_instruction = _build_system_instruction(state)
    function_call = await llm.decide_next_action(
        contents=state["contents"], system_instruction=system_instruction
    )

    if function_call is None:
        return {
            "contents": state["contents"] + [_text_turn("user", _NUDGE_TEXT)],
            "turn_count": state["turn_count"] + 1,
            "pending_action": None,
        }

    call_args = dict(function_call.args or {})
    return {
        "contents": state["contents"]
        + [{"role": "model", "parts": [{"function_call": {"name": function_call.name, "args": call_args}}]}],
        "turn_count": state["turn_count"] + 1,
        "pending_action": {"name": function_call.name, "args": call_args},
    }


def route_after_agent(state: AgentState) -> str:
    pending = state.get("pending_action")
    if pending is None:
        return "agent"
    if pending["name"] == "_safety_stop":
        return "safety_stop"
    return _TOOL_NODE_NAMES.get(pending["name"], "agent")


async def do_read_report(state: AgentState) -> dict[str, Any]:
    async with AsyncSessionLocal() as db:
        result = await tools.read_report(db, patient_id=uuid.UUID(state["patient_id"]))
    return {"contents": _with_function_response(state, "read_report", result)}


async def do_check_rules(state: AgentState) -> dict[str, Any]:
    args = state["pending_action"]["args"] if state["pending_action"] else {}
    async with AsyncSessionLocal() as db:
        result = await tools.check_rules(
            db, patient_id=uuid.UUID(state["patient_id"]), answers=args.get("answers", {})
        )
    update: dict[str, Any] = {"contents": _with_function_response(state, "check_rules", result)}
    if result["suggested_actions"]:
        update["urgency"] = "urgent"
    return update


async def do_flag_urgent(state: AgentState) -> dict[str, Any]:
    args = state["pending_action"]["args"] if state["pending_action"] else {}
    async with AsyncSessionLocal() as db:
        result = await tools.flag_urgent(
            db, conversation_id=uuid.UUID(state["conversation_id"]), reason=args.get("reason", "")
        )
    return {
        "contents": _with_function_response(state, "flag_urgent", result),
        "urgency": "urgent",
    }


async def do_alert_nurse(state: AgentState) -> dict[str, Any]:
    args = state["pending_action"]["args"] if state["pending_action"] else {}
    async with AsyncSessionLocal() as db:
        result = await tools.alert_nurse(
            db,
            patient_id=uuid.UUID(state["patient_id"]),
            conversation_id=uuid.UUID(state["conversation_id"]),
            message=args.get("message", ""),
        )
    return {"contents": _with_function_response(state, "alert_nurse", result)}


async def do_web_search(state: AgentState) -> dict[str, Any]:
    args = state["pending_action"]["args"] if state["pending_action"] else {}
    answer = await search.web_search(query=args.get("query", ""))
    return {"contents": _with_function_response(state, "web_search", {"result": answer})}


async def do_send_message(state: AgentState) -> dict[str, Any]:
    args = state["pending_action"]["args"] if state["pending_action"] else {}
    async with AsyncSessionLocal() as db:
        result = await tools.send_message(
            db, conversation_id=uuid.UUID(state["conversation_id"]), content=args.get("content", "")
        )
    return {"contents": _with_function_response(state, "send_message", result)}


async def await_patient_reply(state: AgentState) -> dict[str, Any]:
    patient_text = interrupt({"reason": "awaiting_patient_reply"})
    return {"contents": state["contents"] + [_text_turn("user", str(patient_text))]}


async def do_request_bed(state: AgentState) -> dict[str, Any]:
    args = state["pending_action"]["args"] if state["pending_action"] else {}
    async with AsyncSessionLocal() as db:
        result = await tools.request_bed(
            db,
            patient_id=uuid.UUID(state["patient_id"]),
            conversation_id=uuid.UUID(state["conversation_id"]),
            reason=args.get("reason", ""),
        )
    return {
        "contents": _with_function_response(state, "request_bed", result),
        "urgency": "urgent",
    }


async def await_bed_decision(state: AgentState) -> dict[str, Any]:
    decision = interrupt({"reason": "awaiting_bed_approval"})
    approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
    note = (
        "The doctor approved the bed request. Let the patient know a bed has been arranged."
        if approved
        else "The doctor rejected the bed request. Let the patient know and suggest next steps."
    )
    return {"contents": state["contents"] + [_text_turn("user", note)]}


async def safety_stop(state: AgentState) -> dict[str, Any]:
    conversation_id = uuid.UUID(state["conversation_id"])
    async with AsyncSessionLocal() as db:
        await tools.send_message(
            db,
            conversation_id=conversation_id,
            content=(
                "I'm having trouble continuing this check-in automatically, so I've asked a member "
                "of your care team to follow up with you directly. Thank you for your patience."
            ),
        )
        await tools.alert_nurse(
            db,
            patient_id=uuid.UUID(state["patient_id"]),
            conversation_id=conversation_id,
            message="Agent conversation ended without resolution after maximum turns; needs manual review.",
        )
        conversation = await conversation_crud.get_by_id(db, conversation_id)
        if conversation is not None:
            await conversation_crud.set_status(db, conversation=conversation, status=ConversationStatus.CLOSED)
    return {}


def build_graph() -> StateGraph:
    builder = StateGraph(AgentState)
    builder.add_node("load_context", load_context)
    builder.add_node("agent", agent_node)
    builder.add_node("do_read_report", do_read_report)
    builder.add_node("do_check_rules", do_check_rules)
    builder.add_node("do_flag_urgent", do_flag_urgent)
    builder.add_node("do_alert_nurse", do_alert_nurse)
    builder.add_node("do_send_message", do_send_message)
    builder.add_node("await_patient_reply", await_patient_reply)
    builder.add_node("do_request_bed", do_request_bed)
    builder.add_node("await_bed_decision", await_bed_decision)
    builder.add_node("do_web_search", do_web_search)
    builder.add_node("safety_stop", safety_stop)

    builder.add_edge(START, "load_context")
    builder.add_edge("load_context", "agent")
    builder.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "agent": "agent",
            "do_read_report": "do_read_report",
            "do_check_rules": "do_check_rules",
            "do_flag_urgent": "do_flag_urgent",
            "do_alert_nurse": "do_alert_nurse",
            "do_send_message": "do_send_message",
            "do_request_bed": "do_request_bed",
            "do_web_search": "do_web_search",
            "safety_stop": "safety_stop",
        },
    )
    builder.add_edge("do_read_report", "agent")
    builder.add_edge("do_check_rules", "agent")
    builder.add_edge("do_flag_urgent", "agent")
    builder.add_edge("do_alert_nurse", "agent")
    builder.add_edge("do_send_message", "await_patient_reply")
    builder.add_edge("await_patient_reply", "agent")
    builder.add_edge("do_request_bed", "await_bed_decision")
    builder.add_edge("await_bed_decision", "agent")
    builder.add_edge("do_web_search", "agent")
    builder.add_edge("safety_stop", END)
    return builder

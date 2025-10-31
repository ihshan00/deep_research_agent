import uuid
import threading
import time
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from typing import Optional
import traceback
import asyncio

from .graph_builder import (
    ResearchState, clarify_question, plan_research,
    search_sources, extract_answers, verify_information,
    assess_risk, summarize_findings, build_graph
)
from app import logger

app = FastAPI()

_thread_session_map = {}

def _run_research_pipeline(session_id: str, query: str, clarification_answer: str = None):
    """
    Execute the research pipeline for a given session. Runs in a separate thread.
    """
    global current_session
    current_session = session_id
    _thread_session_map[threading.current_thread().name] = session_id

    try:
        state = ResearchState(original_query=query, session_id=session_id)
        if clarification_answer:
            state.user_clarification = clarification_answer

        if not clarification_answer:
            clarify_question(state)
            if state.clarification_needed:
                logger.mark_done(session_id)
                return

        plan_research(state)
        search_sources(state)
        extract_answers(state)
        verify_information(state)
        assess_risk(state)
        summarize_findings(state)

        logger.save_state(session_id, state)
        logger.mark_done(session_id)

    except Exception as e:
        logger.log(session_id, f"❌ *Error during research:* {e}")
        logger.mark_done(session_id)

@app.post("/research")
async def start_research(
    request: Request,
    query: str,
    clarification_answer: Optional[str] = None,
    session_id: Optional[str] = None
):
    session_id = session_id or f"session_{hash(query)}"
    
    initial_state = ResearchState(original_query=query, session_id=session_id)

    if clarification_answer:
        initial_state.user_clarification = clarification_answer

    graph = build_graph()
    final_state = None

    try:
        async for state_dict in graph.astream(initial_state):
            if isinstance(state_dict, dict) and len(state_dict) == 1:
                state_data = next(iter(state_dict.values()))
            else:
                state_data = state_dict

            state = ResearchState(**state_data)
            final_state = state
            logger.save_state(session_id, final_state)

            if hasattr(state, "step") and hasattr(state, "log_message"):
                logger.log(state.session_id, f"[{state.step}] {state.log_message}")

        logger.mark_done(session_id)

        return {
            "session_id": session_id,
            "query": final_state.original_query,
            "clarification_question": final_state.clarification_question,
            "clarification_needed": final_state.clarification_needed,
            "user_clarification": final_state.user_clarification,
            "subquestions": final_state.subquestions,
            "extracted_answers": final_state.extracted_answers,
            "final_summary": final_state.final_summary,
            "verification_notes": final_state.verification_notes,
            "risk_assessment": final_state.risk_assessment,
            "logs": logger.get_logs(session_id)
        }

    except Exception as e:
        error_msg = f"❌ *Exception during research:* {str(e)}\n{traceback.format_exc()}"
        logger.log(session_id, error_msg)
        logger.mark_done(session_id)
        raise HTTPException(status_code=500, detail=error_msg)

@app.get("/result/{session_id}")
async def get_final_result(session_id: str):
    logs = logger.get_logs(session_id)
    if not logs:
        raise HTTPException(status_code=404, detail="Session not found or no logs available.")

    state = logger.get_state(session_id)
    if not state:
        raise HTTPException(status_code=404, detail="Final result not available.")

    return {
        "session_id": session_id,
        "query": state.original_query,
        "clarification_question": state.clarification_question,
        "clarification_needed": state.clarification_needed,
        "user_clarification": state.user_clarification,
        "subquestions": state.subquestions,
        "extracted_answers": state.extracted_answers,
        "final_summary": state.final_summary,
        "verification_notes": state.verification_notes,
        "risk_assessment": state.risk_assessment,
    }
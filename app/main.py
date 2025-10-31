import uuid
import threading
import time
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from .graph_builder import ResearchState, clarify_question, plan_research, search_sources, extract_answers, verify_information, assess_risk, summarize_findings,build_graph
from app import logger

app = FastAPI()

# We will use a thread-local or global variable to track current session in each thread for logging.
# Using a global dictionary mapping thread name -> session_id for logger context.
_thread_session_map = {}

def _run_research_pipeline(session_id: str, query: str, clarification_answer: str = None):
    """
    Execute the research pipeline for a given session. Runs in a separate thread.
    """
    global current_session
    # Set current session for logging context in this thread
    current_session = session_id
    _thread_session_map[threading.current_thread().name] = session_id

    try:
        # Initialize state
        state = ResearchState(original_query=query, session_id=session_id)
        if clarification_answer:
            state.user_clarification = clarification_answer

        # Step 1: Clarification (only if no user clarification provided yet)
        if not clarification_answer:
            clarify_question(state)
            if state.clarification_needed:
                # If clarification needed, stop here to await user input
                logger.mark_done(session_id)
                return  # pause pipeline until user provides clarification
        # If user already provided clarification or no clarification needed, proceed

        # Step 2: Research Brief (plan sub-questions)
        plan_research(state)

        # Step 3: Search sources for each sub-question
        search_sources(state)

        # Step 4: Extract/summarize answers from sources
        extract_answers(state)

        # Step 5: Verify information consistency
        verify_information(state)

        # Step 6: Assess risk and source credibility
        assess_risk(state)

        # Step 7: Summarize all findings into final report
        summarize_findings(state)

        # Mark session as done (research completed)
        logger.mark_done(session_id)
    except Exception as e:
        logger.log(session_id, f"❌ *Error during research:* {e}")
        logger.mark_done(session_id)

  # your LangGraph workflow

@app.post("/research")
async def start_research(query: str):
    session_id = f"session_{hash(query)}"
    initial_state = ResearchState(original_query=query, session_id=session_id)
    graph = build_graph()

    async for state_dict in graph.astream(initial_state):
        # Extract the inner state regardless of which node produced it
        if isinstance(state_dict, dict) and len(state_dict) == 1:
            state_data = next(iter(state_dict.values()))
        else:
            state_data = state_dict

        # Reconstruct typed state object
        state = ResearchState(**state_data)

        # Log current progress
        if hasattr(state, "step") and hasattr(state, "log_message"):
            logger.log(state.session_id, f"[{state.step}] {state.log_message}")

    logger.mark_done(session_id)
    return {"session_id": session_id}


@app.get("/stream/{session_id}")
async def stream_logs(session_id: str):
    """
    Stream the log messages for a given session in real time.
    The response is a text stream where each line is a new log entry.
    """
    # If session has no logs at all, return an error
    if session_id not in _thread_session_map.values() and not logger.get_logs(session_id):
        raise HTTPException(status_code=404, detail="Session not found")

    # Set up an async generator to yield log messages as they come
    async def log_generator():
        last_index = 0
        # If session was streamed before, start after last sent index
        # (To avoid re-sending older logs on reconnect, we track last_index)
        # Here we simply start from current length to send only new logs
        last_index = len(logger.get_logs(session_id))
        while True:
            # Get all logs up to now
            logs = logger.get_logs(session_id)
            # Stream any new log messages
            if last_index < len(logs):
                for msg in logs[last_index:]:
                    # Yield each new log line
                    yield msg + "\n"
                last_index = len(logs)
            # If session is done and no new logs, break out
            if logger.is_session_done(session_id):
                break
            # Otherwise, wait a moment and continue
            await asyncio.sleep(0.1)
        # Once done, optionally yield a special marker or just return
        yield "[END_OF_STREAM]\n"

    return StreamingResponse(log_generator(), media_type="text/plain")

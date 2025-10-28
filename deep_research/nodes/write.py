"""Report writing node."""

from datetime import datetime
from typing import Dict
from uuid import uuid4

from deep_research.models.schema import CompletedEvent
from deep_research.utils.llm import get_model_by_name
from deep_research.utils.prompts import WRITE_PROMPT


def write_node(state: Dict) -> Dict:
    """Generate final research report."""
    model = get_model_by_name("gpt-oss-20b-free") 
    
    response = model.invoke(
        WRITE_PROMPT.format(
            research_brief=state["research_brief"].model_dump_json(),
            verified_facts=[f.model_dump_json() for f in state["facts"]],
            risk_summary=state["risk_summary"].model_dump_json(),
            query_log=state["query_log"],
        )
    )
    
    # Create completion event
    end_time = datetime.utcnow()
    duration = (end_time - state["start_time"]).total_seconds()
    
    event = CompletedEvent(
        session_id=uuid4(),
        report_markdown=response["report_markdown"],
        facts_summary=[{
            "id": f.id,
            "content": f.short_content,
            "confidence": f.final_confidence
        } for f in state["facts"]],
        duration_seconds=duration
    )
    
    state["events"].append(event)
    state["report"] = response["report_markdown"]
    
    # Add audit summary
    state["audit_summary"] = {
        "coverage_score": response["coverage_score"],
        "iterations": state["iteration"],
        "runtime_seconds": duration,
        "models_used": list(set(e.model_used for e in state["query_log"] if e.model_used)),
        "cached_hits": sum(1 for e in state["query_log"] if e.cached),
        "errors": [e.error for e in state["query_log"] if e.error]
    }
    
    return state
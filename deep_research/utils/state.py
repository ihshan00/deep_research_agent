"""State management utilities for the research pipeline."""

from typing import Dict, Any, Optional
from datetime import datetime
from uuid import uuid4

from deep_research.models.pipeline import PipelineState
from deep_research.models.schema import ResearchBrief, RiskSummary


def create_pipeline_state(config: Optional[Dict[str, Any]] = None) -> PipelineState:
    """Create a new pipeline state with all required fields initialized."""
    config = config or {}
    
    return PipelineState(
        # System fields with auto-generated values
        session_id=str(uuid4()),
        start_time=datetime.utcnow(),
        
        # Lists initialized as empty
        facts=[],
        events=[],
        query_log=[],
        iteration_summaries=[],
        subagents=[],
        
        # Counters initialized to 0
        iteration=0,
        previous_facts_count=0,
        
        # Configuration values with defaults
        max_iterations=config.get("max_iterations", 3),
        max_runtime=config.get("max_runtime", 180),
        
        # Status fields
        complete=False,
        
        # Initialize optional fields with default values
        research_brief=ResearchBrief(
            target_name="Default Target",
            target_type="topic",
            depth=1,
            primary_questions=["What is the significance of this topic?"],
            success_criteria=["Comprehensive understanding of the topic"]
        ),
        risk_summary=RiskSummary(
            overall_score=0.0,
            category_scores={},
            top_red_flags=[]
        ),
        report=None,
        audit_summary={}
    )


def convert_to_node_input(state: PipelineState, query: str) -> Dict[str, Any]:
    """Convert pipeline state to node input format."""
    # Ensure risk_summary remains a RiskSummary object
    state_dict = state.model_dump()
    if isinstance(state.risk_summary, RiskSummary):
        state_dict["risk_summary"] = state.risk_summary

    return {
        "state": state_dict,
        "input": query
    }


def convert_from_node_output(node_output: Dict[str, Any]) -> PipelineState:
    """Convert node output back to pipeline state."""
    if not isinstance(node_output, dict):
        raise ValueError(f"Expected dict output from node, got {type(node_output)}")
    
    state_dict = node_output.get("state", {})
    if not isinstance(state_dict, dict):
        raise ValueError(f"Expected dict state in node output, got {type(state_dict)}")
    
    return PipelineState(**state_dict)


def validate_pipeline_state(state: PipelineState) -> None:
    """Validate pipeline state for consistency."""
    if not state.session_id:
        raise ValueError("Pipeline state missing session_id")
        
    if not state.start_time:
        raise ValueError("Pipeline state missing start_time")
        
    if state.iteration < 0:
        raise ValueError("Pipeline state has negative iteration count")
        
    if state.max_iterations <= 0:
        raise ValueError("Pipeline state has invalid max_iterations")
        
    if state.max_runtime <= 0:
        raise ValueError("Pipeline state has invalid max_runtime")
        
    # Validate all lists are initialized
    if state.facts is None:
        raise ValueError("Pipeline state facts list is None")
    if state.events is None:
        raise ValueError("Pipeline state events list is None")
    if state.query_log is None:
        raise ValueError("Pipeline state query_log is None")
    if state.iteration_summaries is None:
        raise ValueError("Pipeline state iteration_summaries is None")
    if state.subagents is None:
        raise ValueError("Pipeline state subagents is None")
        
    # Validate optional fields have proper types when present
    if state.research_brief is not None and not isinstance(state.research_brief, ResearchBrief):
        raise ValueError("Pipeline state has invalid research_brief type")
    if state.risk_summary is not None and not isinstance(state.risk_summary, RiskSummary):
        raise ValueError("Pipeline state has invalid risk_summary type")
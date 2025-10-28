"""Verification and risk assessment nodes."""

from typing import Dict, List, Optional
from uuid import uuid4

from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

from deep_research.models.schema import (
    ResearchBrief,
    Fact,
    FactEvent,
    RiskEvent,
    RiskFlag,
    RiskSummary,
    VerificationStatus,
)
from deep_research.utils.llm import get_model_by_name
from deep_research.utils.prompts import RISK_PROMPT, VERIFICATION_PROMPT
from deep_research.utils.exceptions import ModelError


class AnalysisState(BaseModel):
    """State for the analysis phase."""
    
    research_brief: ResearchBrief
    facts: List[Fact] = Field(default_factory=list)
    events: List[Dict] = Field(default_factory=list)
    risk_summary: Optional[RiskSummary] = None
    verified_facts_count: int = 0


def verification_node(state: AnalysisState) -> AnalysisState:
    """Verify facts and compute confidence scores."""
    try:
        model = get_model_by_name("claude-2")  # Use Claude for verification
        
        verified_facts = []
        for fact in state.facts:
            response = model.invoke(
                VERIFICATION_PROMPT.format(
                    fact=fact.model_dump_json(),
                    all_facts=[f.model_dump_json() for f in state.facts]
                )
            )
        
        # Update fact with verification results
        fact.verification_status = VerificationStatus(response["verification_status"])
        fact.final_confidence = response["final_confidence"]
        
        # Create verification event
        event = FactEvent(
            session_id=uuid4(),
            node="verification",
            fact=fact.id,
            verification_status=fact.verification_status,
            evidence_refs=response["evidence_refs"]
        )
        state.events.append(event)
        verified_facts.append(fact)

        state.facts = verified_facts
        state.verified_facts_count = len(verified_facts)
        return state
        
    except Exception as e:
        raise ModelError(
            str(e),
            model_name="claude-2",
            state=state.model_dump()
        ) from e


def risk_node(state: AnalysisState) -> AnalysisState:
    """Assess risks based on verified facts."""
    try:
        model = get_model_by_name("gemini-pro")  # Use Gemini for risk analysis
        
        response = model.invoke(
            RISK_PROMPT.format(
                facts=[f.model_dump_json() for f in state.facts],
                research_brief=state.research_brief.model_dump_json()
            )
        )

        # Create risk summary
        risk_summary = RiskSummary(
            overall_score=response["overall_score"],
            category_scores=response["category_scores"],
            top_red_flags=[RiskFlag.model_validate_json(f) for f in response["red_flags"]]
        )

        # Assign risk summary to state
        state.risk_summary = risk_summary

        # Create risk events
        for flag in risk_summary.top_red_flags:
            event = RiskEvent(
                session_id=uuid4(),
                flag=flag
            )
            state.events.append(event)

        return state
            
    except Exception as e:
        raise ModelError(
            str(e),
            model_name="gemini-pro",
            state=state.model_dump()
        ) from e


def create_analysis_graph() -> StateGraph:
    """Create the analysis phase workflow."""
    # Initialize graph with state schema
    workflow = StateGraph(AnalysisState)
    
    # Add nodes
    workflow.add_node("verification", verification_node)
    workflow.add_node("risk", risk_node)
    
    # Add edges
    workflow.set_entry_point("verification")
    workflow.add_edge("verification", "risk")
    
    # Define edge mapping for risk node
    def edge_mapper(state: AnalysisState) -> str:
        """Determine next node based on analysis state."""
        if state.risk_summary is not None:
            return "end"
        return "risk"
    
    workflow.add_conditional_edges(
        "risk",
        edge_mapper,
        {"end": END, "risk": "risk"}
    )
    
    # Compile the graph into a runnable
    return workflow.compile()
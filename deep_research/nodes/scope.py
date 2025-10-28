"""Scope and planning nodes for the research pipeline."""

from typing import Dict, List, Optional, Tuple, Union
from uuid import uuid4

from langgraph.graph import END, StateGraph
from pydantic import BaseModel

from deep_research.utils.exceptions import ModelError

from deep_research.models.schema import (
    PlanningEvent,
    ResearchBrief,
    SearchQuery,
)
from deep_research.utils.llm import get_model_by_name
from deep_research.utils.prompts import PLANNING_PROMPT, SCOPE_PROMPT


class ScopingState(BaseModel):
    """State for the scoping phase."""
    
    session_id: str
    research_brief: Optional[ResearchBrief] = None
    clarification_count: int = 0
    max_clarifications: int = 2


def scope_node(state: ScopingState, user_input: str) -> Tuple[ScopingState, List[str]]:
    """Process user input and create research brief."""
    model = get_model_by_name("gemini-pro")  # Primary model for scoping
    
    # If research brief is missing crucial details, ask clarifying questions
    if state.research_brief is None and state.clarification_count < state.max_clarifications:
        response = model.invoke(
            SCOPE_PROMPT.format(user_input=user_input)
        )
        
        if "CLARIFICATION_NEEDED" in response:
            state.clarification_count += 1
            return state, [response.strip()]
    
    # Generate research brief
    response = model.invoke(
        SCOPE_PROMPT.format(user_input=user_input)
    )
    
    research_brief = ResearchBrief.model_validate_json(response)
    state.research_brief = research_brief
    
    return state, []


def planning_node(state: Dict) -> Dict:
    """Generate search queries based on research brief."""
    model = get_model_by_name("claude-2")  # Secondary model for planning
    
    response = model.invoke(
        PLANNING_PROMPT.format(
            research_brief=state["research_brief"].model_dump_json()
        )
    )
    
    # Parse response into SearchQuery objects
    queries = [SearchQuery.model_validate_json(q) for q in response["queries"]]
    
    # Create planning event
    planning_event = PlanningEvent(
        session_id=uuid4(),
        brief_summary=response["brief_summary"],
        queries=queries
    )
    
    state["events"].append(planning_event)
    state["queries"] = queries
    state["parallelize"] = response.get("parallelize_hint", "no") == "yes"
    
    return state


def create_scope_graph() -> StateGraph:
    """Create the scope phase workflow."""
    workflow = StateGraph(ScopingState)
    
    # Add nodes
    workflow.add_node("scope", scope_node)
    
    # Add edges
    workflow.set_entry_point("scope")
    
    def conditional_edge_handler(state_and_output):
        """Determine the next node based on state and output."""
        state, clarification_needed = state_and_output
        if clarification_needed:
            return "needs_clarification"
        return "complete"
    
    # If clarification needed, loop back to scope
    workflow.add_conditional_edges(
        "scope",
        conditional_edge_handler,
        {
            "needs_clarification": "scope",  # Loop back for more clarification
            "complete": END  # End when no more clarification needed
        }
    )
    
    # Compile the graph into a runnable
    return workflow.compile()
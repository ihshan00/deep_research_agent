"""Supervisor and subagent nodes for orchestrating research."""

from datetime import datetime
from typing import Dict, List, Optional
from uuid import uuid4

from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

from deep_research.models.schema import (
    Fact,
    IterationSummary,
    ResearchBrief,
    SearchEvent,
)
from deep_research.utils.exceptions import ModelError, SearchError

from deep_research.models.schema import (
    Fact,
    IterationSummary,
    QueryLogEntry,
    SearchEvent,
)
from deep_research.utils.llm import get_model_by_name
from deep_research.utils.prompts import SUBAGENT_PROMPT, SUPERVISOR_PROMPT
from deep_research.utils.search import search_documents, search_web


class ResearchState(BaseModel):
    """State for the research phase."""
    
    research_brief: ResearchBrief
    facts: List[Fact] = Field(default_factory=list)
    events: List[Dict] = Field(default_factory=list)
    query_log: List[Dict] = Field(default_factory=list)
    iteration_summaries: List[IterationSummary] = Field(default_factory=list)
    iteration: int = 0
    previous_facts_count: int = 0
    max_iterations: int = 3
    complete: bool = False
    subagents: List["SubagentState"] = Field(default_factory=list)


class SubagentState(BaseModel):
    """State for a research subagent."""
    
    subtopic: str
    queries: List[str]
    facts: List[Fact] = Field(default_factory=list)
    search_results: List[Dict] = Field(default_factory=list)
    model_used: str
    error: Optional[str] = None


# Needed for forward reference in ResearchState
ResearchState.model_rebuild()


def supervisor_node(state: ResearchState) -> ResearchState:
    """Orchestrate research process and manage subagents."""
    try:
        model = get_model_by_name("gemini-pro")  # Primary model for scoping
        
        # Evaluate current coverage and plan next actions
        response = model.invoke(
            SUPERVISOR_PROMPT.format(
                research_brief=state.research_brief.model_dump_json(),
                current_facts=state.facts,
                iteration=state.iteration,
            )
        )
    except Exception as e:
        raise ModelError(
            str(e),
            model_name="gemini-pro",
            state=state.model_dump()
        ) from e
    
    # Create new subagents if needed
    if response["spawn_agents"]:
        for agent_config in response["agent_configs"]:
            subagent_state = SubagentState(
                subtopic=agent_config["subtopic"],
                queries=agent_config["queries"],
                model_used="gemini-pro"
            )
            state["subagents"].append(subagent_state)
    
    # Update iteration summary
    summary = IterationSummary(
        new_facts_count=len(state["facts"]) - state["previous_facts_count"],
        coverage_estimate=response["coverage_estimate"],
        next_actions=response["next_actions"]
    )
    state["iteration_summaries"].append(summary)
    
    # Check termination conditions
    if (response["coverage_estimate"] >= state["research_brief"].depth or
        state["iteration"] >= state["max_iterations"] or
        response["stop_research"]):
        state["complete"] = True
    
    state["iteration"] += 1
    return state


def subagent_node(subagent_state: SubagentState) -> SubagentState:
    """Execute research queries and extract facts."""
    planning_model = get_model_by_name("gemini-pro")
    analysis_model = get_model_by_name("gemini-pro")
    
    try:
        for query in subagent_state.queries[:3]:  # Limit to 3 queries
            # Search web and fetch documents
            search_results = search_web(query)
            documents = search_documents(search_results[:3])  # Limit to top 3 docs
            
            # Extract facts
            response = analysis_model.invoke(
                SUBAGENT_PROMPT.format(
                    query=query,
                    documents=documents
                )
            )
            
            # Parse and dedupe facts
            new_facts = [Fact.model_validate_json(f) for f in response["facts"]]
            subagent_state.facts.extend(new_facts)
            
            # If no useful results, get refined queries
            if not new_facts:
                refinement = planning_model.invoke(
                    "Refine the following query that returned no useful results: " + query
                )
                subagent_state.queries.extend(refinement["refined_queries"][:2])
            
            subagent_state.search_results.extend(search_results)
            
    except Exception as e:
        subagent_state.error = str(e)
    
    return subagent_state


def create_research_graph() -> StateGraph:
    """Create the research phase workflow."""
    # Initialize graph with state schema
    workflow = StateGraph(ResearchState)
    
    # Add nodes
    workflow.add_node("supervisor", supervisor_node)
    workflow.add_node("subagent", subagent_node)
    
    # Add edges
    workflow.set_entry_point("supervisor")
    
    # Define edge mapping
    def edge_mapper(state: ResearchState) -> str:
        """Determine next node based on research state."""
        if state.complete:
            return "end"
        if state.iteration >= state.max_iterations:
            return "end"
        return "subagent"
    
    # Supervisor spawns subagents in parallel if possible
    workflow.add_edge("supervisor", "subagent")
    
    # Subagents return to supervisor for next iteration
    workflow.add_edge("subagent", "supervisor")
    
    # Exit when research is complete
    workflow.add_conditional_edges(
        "supervisor",
        edge_mapper,
        {"end": END, "subagent": "subagent"}
    )
    
    # Compile the graph into a runnable
    return workflow.compile()
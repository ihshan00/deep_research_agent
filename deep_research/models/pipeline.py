"""Pipeline state schemas."""

from datetime import datetime
from typing import Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

from deep_research.models.schema import (
    Fact,
    IterationSummary,
    QueryLogEntry,
    ResearchBrief,
    RiskSummary,
    SubagentState,
)


class PipelineState(BaseModel):
    """Overall state for the research pipeline."""
    
    session_id: str = Field(default_factory=lambda: str(uuid4()))
    start_time: datetime = Field(default_factory=datetime.utcnow)
    research_brief: Optional[ResearchBrief] = None
    facts: List[Fact] = Field(default_factory=list)
    events: List[Dict] = Field(default_factory=list)
    query_log: List[QueryLogEntry] = Field(default_factory=list)
    iteration_summaries: List[IterationSummary] = Field(default_factory=list)
    iteration: int = 0
    previous_facts_count: int = 0
    max_iterations: int = 3
    max_runtime: int = 180
    subagents: List[SubagentState] = Field(default_factory=list)
    complete: bool = False
    risk_summary: Optional[RiskSummary] = None
    report: Optional[str] = None
    audit_summary: Optional[Dict] = None
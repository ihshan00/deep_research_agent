"""Data models for the Deep Research Agent."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Union
from uuid import UUID

from pydantic import BaseModel, Field


class TargetType(str, Enum):
    PERSON = "person"
    ORGANIZATION = "org"
    TOPIC = "topic"
    EVENT = "event"


class EntityType(str, Enum):
    PERSON = "person"
    ORGANIZATION = "org"
    LOCATION = "location"
    DATE = "date"
    EVENT = "event"


class VerificationStatus(str, Enum):
    CORROBORATED = "corroborated"
    UNVERIFIED = "unverified"
    CONTRADICTED = "contradicted"


class ResearchBrief(BaseModel):
    """Research brief containing target information and research parameters."""
    
    target_name: str
    target_type: TargetType
    depth: int = Field(ge=1, le=3)
    primary_questions: List[str]
    excluded_topics: List[str] = []
    success_criteria: List[str]
    max_runtime: int = 180  # seconds


class SearchQuery(BaseModel):
    """Search query with metadata."""
    
    query: str
    rationale: str
    expected_findings: List[str]
    priority: int = Field(ge=1, le=5)


class SourceReference(BaseModel):
    """Reference to a source document."""
    
    url: str
    title: str
    rank: int = Field(ge=1)


class Entity(BaseModel):
    """Named entity with type information."""
    
    name: str
    type: EntityType
    aliases: List[str] = []


class Fact(BaseModel):
    """Extracted fact with metadata."""
    
    id: UUID
    short_content: str = Field(max_length=160)
    category: str
    entities: List[Entity] = []
    source_refs: List[SourceReference] = []
    snippet_safe: str = Field(max_length=200)
    extraction_confidence: float = Field(ge=0, le=100)
    final_confidence: Optional[float] = Field(None, ge=0, le=100)
    verification_status: Optional[VerificationStatus] = None


class RiskFlag(BaseModel):
    """Risk flag with severity and evidence."""
    
    id: UUID
    category: str
    severity: int = Field(ge=1, le=5)
    description: str
    evidence_refs: List[SourceReference]


class RiskSummary(BaseModel):
    """Overall risk assessment summary."""
    
    overall_score: float = Field(ge=0, le=100)
    category_scores: Dict[str, float]
    top_red_flags: List[RiskFlag]


class QueryLogEntry(BaseModel):
    """Log entry for a search query."""
    
    query: str
    tool: str
    results_count: int
    cached: bool
    timestamp: datetime
    model_used: Optional[str]
    error: Optional[str]


class IterationSummary(BaseModel):
    """Summary of a research iteration."""
    
    new_facts_count: int
    coverage_estimate: float = Field(ge=0, le=100)
    next_actions: List[str]


class PersonaProfile(BaseModel):
    """Evaluation persona profile."""
    
    persona_id: UUID
    canonical_name: str
    known_aliases: List[str]
    test_goals: Dict[str, List[str]]
    expected_facts: List[Dict[str, str]]
    evaluation_thresholds: Dict[str, float]


class SSEvent(BaseModel):
    """Server-Sent Event base model."""
    
    session_id: UUID
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class PlanningEvent(SSEvent):
    """Planning phase event."""
    
    node: str = "planning"
    brief_summary: str
    queries: List[SearchQuery]


class SearchEvent(SSEvent):
    """Search phase event."""
    
    node: str = "search"
    query: str
    results_count: int
    top_results: List[Dict[str, str]]


class FactEvent(SSEvent):
    """Fact discovery/verification event."""
    
    node: str
    fact: Union[Fact, UUID]
    verification_status: Optional[VerificationStatus] = None
    evidence_refs: Optional[List[SourceReference]] = None


class RiskEvent(SSEvent):
    """Risk assessment event."""
    
    node: str = "risk"
    flag: RiskFlag


class ProgressEvent(SSEvent):
    """Progress update event."""
    
    percent: float = Field(ge=0, le=100)
    stage: str


class CompletedEvent(SSEvent):
    """Research completion event."""
    
    report_markdown: str
    facts_summary: List[Dict[str, Union[UUID, str, float]]]
    duration_seconds: float


class ErrorEvent(SSEvent):
    """Error event from pipeline execution."""
    
    node: str = "error"
    error: str
    stage: str


class SubagentState(BaseModel):
    """State tracking for individual research subagents."""
    
    agent_id: UUID
    name: str 
    role: str
    status: str = "idle"  # idle, active, completed, error
    last_action: Optional[str] = None
    assigned_tasks: List[str] = Field(default_factory=list)
    completed_tasks: List[str] = Field(default_factory=list)
    error: Optional[str] = None
    last_updated: datetime = Field(default_factory=datetime.utcnow)
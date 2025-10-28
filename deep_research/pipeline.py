"""Main research pipeline orchestration."""

from datetime import datetime, timedelta
from typing import Dict, cast, Optional
from uuid import uuid4

from tqdm import tqdm

from langgraph.graph import END, StateGraph

from deep_research.utils.state import (
    create_pipeline_state,
    convert_to_node_input,
    convert_from_node_output,
    validate_pipeline_state
)

from deep_research.models.schema import (
    CompletedEvent,
    ErrorEvent,
    FactEvent,
    PlanningEvent,
    ProgressEvent,
    QueryLogEntry,
    ResearchBrief,
    RiskEvent,
    SearchEvent,
    TargetType,  # Import TargetType here
    RiskSummary,  # Import RiskSummary here
)
from deep_research.models.pipeline import PipelineState
from deep_research.nodes.analysis import create_analysis_graph
from deep_research.nodes.research import create_research_graph
from deep_research.nodes.scope import create_scope_graph
from deep_research.nodes.write import write_node
from deep_research.utils.cache import QueryCache
from deep_research.utils.events import EventEmitter
from deep_research.utils.exceptions import (
    ConfigurationError,
    FactExtractionError,
    ModelError,
    ResearchError,
    RiskAssessmentError,
    SearchError,
)


class ResearchPipeline:
    """Main research pipeline orchestrator."""
    
    def __init__(self, config: Optional[Dict] = None):
        """Initialize the research pipeline."""
        # Set default configuration with full set of required parameters
        self.config = config or {
            "max_runtime": 180,  # 3 minutes
            "max_iterations": 3,
            "max_clarifications": 2,
            "cache_ttl": 86400,  # 24 hours
            "model_fallback": True
        }
        
        # Validate configuration
        self._validate_config()
        
        # Initialize services
        self.cache = QueryCache()
        self.cache.expiration = timedelta(seconds=self.config["cache_ttl"])
        self.events = EventEmitter()
        
        # Test state creation and validation
        test_state = create_pipeline_state(self.config)
        validate_pipeline_state(test_state)
        
        # Create workflow graphs
        self.scope_graph = create_scope_graph()
        self.research_graph = create_research_graph()
        self.analysis_graph = create_analysis_graph()
        
        # Build main pipeline
        self.pipeline = self._build_pipeline()
        
    def _validate_config(self):
        """Validate pipeline configuration."""
        required_fields = {
            "max_runtime": (int, lambda x: x > 0),
            "max_iterations": (int, lambda x: x > 0),
            "max_clarifications": (int, lambda x: x >= 0),
            "cache_ttl": (int, lambda x: x > 0),
            "model_fallback": (bool, lambda x: True)  # Any boolean value is valid
        }
        
        for field, (expected_type, validator) in required_fields.items():
            if field not in self.config:
                raise ConfigurationError(f"Missing required config field: {field}", field)
            
            value = self.config[field]
            if not isinstance(value, expected_type):
                raise ConfigurationError(
                    f"Invalid type for {field}: expected {expected_type.__name__}, got {type(value).__name__}",
                    field
                )
            
            if not validator(value):
                raise ConfigurationError(
                    f"Invalid value for {field}: {value} (must be positive)",
                    field
                )
    
    def _build_pipeline(self) -> StateGraph:
        """Build the complete pipeline graph."""
        # Initialize graph with state schema
        workflow = StateGraph(PipelineState)
        
        # Add all subgraphs and nodes
        workflow.add_node("scope", self.scope_graph)
        workflow.add_node("research", self.research_graph)
        workflow.add_node("analysis", self.analysis_graph)
        workflow.add_node("write", write_node)
        
        # Add interface nodes for state conversion
        def to_scope_state(inputs: Dict):
            """Convert pipeline state to scope state."""
            pipeline_state = inputs["state"]
            scope_state = convert_to_node_input(
                pipeline_state,
                "scope",
                clarification_count=0,
                max_clarifications=self.config["max_clarifications"]
            )
            return {
                "state": scope_state,
                "input": inputs["input"]
            }
            
        def from_scope_state(scope_result: Dict):
            """Convert scope state back to pipeline state."""
            state = scope_result["state"]
            pipeline_state = convert_from_node_output(
                state,
                "scope"
            )
            return {
                "state": pipeline_state,
                "input": scope_result.get("input", "")
            }
        
        # Add state conversion nodes
        workflow.add_node("to_scope", to_scope_state)
        workflow.add_node("from_scope", from_scope_state)
        
        # Add edges with state conversion
        workflow.set_entry_point("to_scope")
        workflow.add_edge("to_scope", "scope")
        workflow.add_edge("scope", "from_scope")
        workflow.add_edge("from_scope", "research")
        workflow.add_edge("research", "analysis")
        
        # Define edge mapping for final stage
        def edge_mapper(state: PipelineState) -> str:
            """Determine next node based on pipeline state."""
            if state.report is not None:
                return "end"
            return "write"
        
        # Add conditional edges from analysis node
        workflow.add_conditional_edges(
            "analysis",
            edge_mapper,
            {"end": END, "write": "write"}
        )
        
        # Add edge from write node to end
        workflow.add_edge("write", END)
        
        # Compile the graph into a runnable
        return workflow.compile()
    
    def _init_state(self) -> PipelineState:
        """Initialize pipeline state with validation."""
        try:
            # Create initial state using utility function
            state = create_pipeline_state(self.config)

            # Ensure all optional fields are initialized
            state.research_brief = state.research_brief or ResearchBrief(
                target_name="Default Target",
                target_type=TargetType.TOPIC,
                depth=1,
                primary_questions=["What is the significance of this topic?"],
                success_criteria=["Comprehensive understanding of the topic"]
            )
            state.risk_summary = state.risk_summary or RiskSummary(
                overall_score=0.0,
                category_scores={},
                top_red_flags=[]
            )
            state.audit_summary = state.audit_summary or {}

            # Validate the created state
            validate_pipeline_state(state)

            return state

        except Exception as e:
            # Wrap any state creation/validation errors
            raise ConfigurationError(
                f"Failed to initialize pipeline state: {str(e)}",
                "state_initialization"
            )
    
    def run(self, query: str) -> Dict[str, any]:
        """Run the research pipeline."""
        # Create an empty state first to handle initialization errors
        state = None
        
        try:
            # Initialize state
            state = self._init_state()
            
            # Validate state after initialization
            if state.max_runtime <= 0:
                raise ConfigurationError("max_runtime must be greater than 0", "max_runtime")
            if state.max_iterations <= 0:
                raise ConfigurationError("max_iterations must be greater than 0", "max_iterations")
            
            # Initialize progress
            progress = tqdm(total=100, desc="Research Progress", leave=True)
            last_progress = 0
            
            def update_progress(current_state: PipelineState) -> PipelineState:
                nonlocal last_progress
                try:
                    current_progress = min(
                        100,
                        20 + (40 * len(current_state.facts) / 10) +  # Facts progress
                        (20 * current_state.iteration / self.config.get("max_iterations", 3))  # Iteration progress
                    )
                    if current_progress > last_progress:
                        progress.update(current_progress - last_progress)
                        last_progress = current_progress
                except Exception as e:
                    self.events.emit_error(Exception("Progress update failed", e))
                return current_state

            # Run pipeline with progress updates
            result = self.pipeline.invoke({
                "state": state,
                "input": query
            })
            progress.close()
            
            # Convert result back to PipelineState and validate
            scope_result = result.get("state", {})
            try:
                # Convert scope result back to pipeline state
                pipeline_state = convert_from_node_output(scope_result, "pipeline")
                validate_pipeline_state(pipeline_state)
                
                # Update research brief and state
                state.research_brief = pipeline_state.research_brief
                state.update(pipeline_state.model_dump(exclude={"session_id"}))
                
                # Process events
                self.events.emit_events(state)
                
                final_state = state
                
            except Exception as e:
                self.events.emit_error(str(state.session_id), f"State conversion error: {str(e)}")
                raise
            
            # Calculate duration
            duration = (datetime.utcnow() - state.start_time).total_seconds()
            
            # Convert state to a JSON-serializable dict
            return {
                "session_id": str(final_state.session_id),
                "research_brief": final_state.research_brief.model_dump() if final_state.research_brief else None,
                "facts": [f.model_dump() for f in final_state.facts],
                # Create facts summary for evaluation
                "facts_summary": [
                    {
                        "content": f.short_content,
                        "confidence": f.final_confidence or f.extraction_confidence
                    }
                    for f in final_state.facts
                ],
                "risk_summary": final_state.risk_summary.model_dump() if final_state.risk_summary else None,
                "report": final_state.report or "",
                "events": [e.model_dump() if hasattr(e, "model_dump") else e for e in final_state.events],
                "query_log": [q.model_dump() for q in final_state.query_log],
                "audit_summary": final_state.audit_summary or {},
                "duration_seconds": duration
            }
            
            # Add error field if something went wrong
            if not final_state.complete:
                result["error"] = "Research pipeline did not complete successfully"
            
            return result
            
        except Exception as e:
            # Log error and return partial results if available
            session_id_value = str(uuid4()) if state is None else str(state.session_id)
            self.events.emit_error(session_id_value, str(e))
            
            error_event = ErrorEvent(
                session_id=session_id_value,
                timestamp=datetime.utcnow(),
                error=str(e),
                stage="pipeline_execution"
            )
            
            # Prepare error response with consistent format
            error_response = {
                "session_id": session_id_value,
                "research_brief": None,
                "facts": [],
                "facts_summary": [],  # Add this for evaluation
                "risk_summary": None,
                "report": "",  # Empty string as default
                "events": [],
                "query_log": [],
                "audit_summary": {},  # Empty dict as default
                "error": str(e),
                "duration_seconds": 0.0  # Add this for completeness
            }
            
            # Add any partial state if available
            if state is not None:
                if state.events:
                    state.events.append(error_event)
                error_response.update({
                    "research_brief": state.research_brief.model_dump() if state.research_brief else None,
                    "facts": [f.model_dump() for f in state.facts],
                    "risk_summary": state.risk_summary.model_dump() if state.risk_summary else None,
                    "events": [e.model_dump() if hasattr(e, "model_dump") else e for e in state.events],
                    "query_log": [q.model_dump() for q in state.query_log],
                })
            
            return error_response
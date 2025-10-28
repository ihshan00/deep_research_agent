"""Event handling and UI feedback system."""

import json
import sys
from datetime import datetime
from typing import Any, Dict, Optional, Union, TYPE_CHECKING

if TYPE_CHECKING:
    from deep_research.models.pipeline import PipelineState
from uuid import UUID

from deep_research.models.schema import (
    CompletedEvent,
    ErrorEvent,
    FactEvent,
    PlanningEvent,
    ProgressEvent,
    RiskEvent,
    SearchEvent,
    SSEvent,
)


class EventEmitter:
    """Handles SSE event emission and UI feedback."""
    
    def __init__(self, stream=sys.stdout):
        self.stream = stream
        
    def _format_event(self, event: SSEvent) -> str:
        """Format event for SSE stream."""
        event_data = event.model_dump()
        
        # Custom JSON encoder to handle UUIDs and datetime
        class CustomJSONEncoder(json.JSONEncoder):
            def default(self, obj):
                if isinstance(obj, UUID):
                    return str(obj)
                elif isinstance(obj, datetime):
                    return obj.isoformat()
                return json.JSONEncoder.default(self, obj)
        
        return f"data: {json.dumps(event_data, cls=CustomJSONEncoder)}\n\n"
    
    def _print_colored(self, text: str, color: str):
        """Print colored text to console."""
        colors = {
            "purple": "\033[95m",
            "blue": "\033[94m",
            "green": "\033[92m",
            "yellow": "\033[93m",
            "red": "\033[91m",
            "end": "\033[0m"
        }
        self.stream.write(f"{colors.get(color, '')}{text}{colors['end']}\n")
        self.stream.flush()
    
    def emit_planning(self, event: PlanningEvent):
        """Emit planning phase events."""
        self._print_colored("🔍 Planning Research Strategy:", "purple")
        self._print_colored(f"  Brief: {event.brief_summary}", "purple")
        for query in event.queries:
            self._print_colored(f"  • Query: {query.query}", "purple")
            self._print_colored(f"    Rationale: {query.rationale}", "purple")
        self.stream.write("\n")
    
    def emit_search(self, event: SearchEvent):
        """Emit search events."""
        self._print_colored("🌐 Searching:", "blue")
        self._print_colored(f"  Query: {event.query}", "blue")
        self._print_colored(f"  Found {event.results_count} results", "blue")
        for result in event.top_results[:3]:  # Show top 3
            self._print_colored(f"  • {result['title']}", "blue")
        self.stream.write("\n")
    
    def emit_fact(self, event: FactEvent):
        """Emit fact discovery/verification events."""
        if event.node == "extraction":
            self._print_colored("📝 Discovered Fact:", "green")
            self._print_colored(f"  {event.fact.short_content}", "green")
            self._print_colored(f"  Confidence: {event.fact.extraction_confidence}%", "green")
        elif event.node == "verification":
            status_color = {
                "corroborated": "green",
                "unverified": "yellow",
                "contradicted": "red"
            }[event.verification_status]
            self._print_colored(f"✓ Verified Fact ({event.verification_status}):", status_color)
            self._print_colored(f"  {event.fact.short_content}", status_color)
        self.stream.write("\n")
    
    def emit_risk(self, event: RiskEvent):
        """Emit risk assessment events."""
        severity = "⚠️" * event.flag.severity
        self._print_colored(f"{severity} Risk Detected:", "red")
        self._print_colored(f"  Category: {event.flag.category}", "red")
        self._print_colored(f"  {event.flag.description}", "red")
        self.stream.write("\n")
    
    def emit_progress(self, event: ProgressEvent):
        """Emit progress updates."""
        self._print_colored(f"⏳ {event.stage.title()}: {event.percent}% complete", "yellow")
        self.stream.write("\n")
    
    def emit_completed(self, event: CompletedEvent):
        """Emit completion event."""
        self._print_colored("✨ Research Complete!", "green")
        self._print_colored(f"Duration: {event.duration_seconds:.1f} seconds", "green")
        self._print_colored("\nKey Findings:", "green")
        for fact in event.facts_summary[:5]:  # Show top 5 facts
            confidence = fact.get("confidence", 0)
            color = "green" if confidence > 80 else "yellow" if confidence > 50 else "red"
            self._print_colored(f"  • {fact['content']} ({confidence:.0f}% confidence)", color)
        self.stream.write("\n")
        
        # Print markdown report
        self.stream.write("\n=== Full Report ===\n")
        self.stream.write(event.report_markdown)
        self.stream.write("\n=================\n")
    
    def emit_events(self, state: "PipelineState"):
        """Process and emit all events from state."""
        for event in state.events:
            if isinstance(event, PlanningEvent):
                self.emit_planning(event)
            elif isinstance(event, SearchEvent):
                self.emit_search(event)
            elif isinstance(event, FactEvent):
                self.emit_fact(event)
            elif isinstance(event, RiskEvent):
                self.emit_risk(event)
            elif isinstance(event, ProgressEvent):
                self.emit_progress(event)
            elif isinstance(event, CompletedEvent):
                self.emit_completed(event)
            elif isinstance(event, ErrorEvent):
                self.emit_error(event.session_id, event.error)
    
    def emit_error(self, session_id: UUID, error: Union[str, Exception]):
        """Emit error events with detailed information."""
        # Create and emit error event
        error_event = ErrorEvent(
            session_id=session_id,
            error=str(error),
            stage="pipeline_execution"
        )
        self.stream.write(self._format_event(error_event))
        
        # Print human-readable error
        self._print_colored("\n❌ Error Occurred:", "red")
        if isinstance(error, Exception):
            self._print_colored(f"Error Type: {type(error).__name__}", "red")
            self._print_colored(f"Message: {str(error)}", "red")
            
            import traceback
            # Print traceback
            self._print_colored("\nTraceback:", "yellow")
            tb_lines = traceback.format_exception(type(error), error, error.__traceback__)
            for line in tb_lines:
                self._print_colored(line.rstrip(), "white")
                
            # Print additional context
            if error.__cause__:
                self._print_colored("\nCaused by:", "yellow")
                self._print_colored(str(error.__cause__), "white")
            
            # Print current state if available
            if hasattr(error, "state"):
                self._print_colored("\nPipeline State:", "yellow")
                self._print_colored(str(error.state), "white")
        else:
            self._print_colored(f"Message: {error}", "red")
            
        self.stream.write("\n")
from typing import Optional
from .models import ResearchState
from langgraph.graph import END

class ResearchSupervisor:
    """
    The supervisor checks the state at each step and decides what to do next.
    Ensures the process flows logically and stops when complete or waiting for user.
    """
    def decide_next_step(self, state: ResearchState) -> str:
        if state.step == "clarification":
            return "await_user" if state.clarification_needed else "plan"
        elif state.step == "plan":
            return "search"
        elif state.step == "search":
            return "extract" if state.search_results else END
        elif state.step == "extract":
            return "verify" if state.extracted_answers else END
        elif state.step == "verify":
            return "risk" if state.verified else END
        elif state.step == "risk":
            return "summarize" if state.risk_assessment else END
        elif state.step == "summarize":
            return "done"
        return END



    def needs_user_input(self, state: ResearchState) -> Optional[str]:
        """
        If the state indicates a clarifying question was asked, return it (meaning we need user input).
        Otherwise, return None.
        """
        if state.clarification_needed and not state.user_clarification:
            return state.clarification_question
        return None

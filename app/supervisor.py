from typing import Optional
from .models import ResearchState

class ResearchSupervisor:
    """
    The supervisor checks the state at each step and decides what to do next.
    Ensures the process flows logically and stops when complete or waiting for user.
    """
    def decide_next_step(self, state: ResearchState) -> str:
            if state.clarification_needed:
                return "await_user"
            elif not state.subquestions:
                return "plan"
            elif not state.search_results:
                return "search"
            elif not state.extracted_answers:
                return "extract"
            elif not state.verified:
                return "verify"
            elif not state.risk_assessment:
                return "risk"
            elif not state.final_summary:
                return "summarize"
            else:
                return "done"

    def needs_user_input(self, state: ResearchState) -> Optional[str]:
        """
        If the state indicates a clarifying question was asked, return it (meaning we need user input).
        Otherwise, return None.
        """
        if state.clarification_needed and not state.user_clarification:
            return state.clarification_question
        return None

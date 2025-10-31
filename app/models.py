
from pydantic import BaseModel, Field
from typing import List, Optional, Dict

class ResearchState(BaseModel):
    # Input and clarifications
    original_query: str
    user_clarification: Optional[str] = None  # answer provided by user for clarification
    clarification_needed: bool = False
    clarification_question: Optional[str] = None

    # Research plan
    subquestions: List[str] = Field(default_factory=list)

    # Collected info
    search_results: List[dict] = Field(default_factory=list)        # List of {"subquestion": str, "source": str, "text": str, "url": str}
    extracted_answers: List[str] = Field(default_factory=list)      # Answers per subquestion with citations
    verified: bool = False
    verification_notes: Optional[str] = None
    risk_assessment: Optional[str] = None
    session_id: Optional[str] = None 
    # Final output
    final_summary: Optional[str] = None

# --- Research Nodes (functions representing each step) ---
    step: Optional[str] = None
    log_message: Optional[str] = None
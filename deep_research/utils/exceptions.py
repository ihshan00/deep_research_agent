"""Custom exceptions for the research pipeline."""

from typing import Dict, Optional


class ResearchError(Exception):
    """Base class for research pipeline errors."""
    
    def __init__(self, message: str, state: Optional[Dict] = None):
        super().__init__(message)
        self.state = state


class ModelError(ResearchError):
    """Error when AI models fail."""
    
    def __init__(self, message: str, model_name: str, state: Optional[Dict] = None):
        super().__init__(f"Model {model_name} error: {message}", state)
        self.model_name = model_name


class SearchError(ResearchError):
    """Error during web search or document retrieval."""
    
    def __init__(self, message: str, query: str, state: Optional[Dict] = None):
        super().__init__(f"Search error for query '{query}': {message}", state)
        self.query = query


class FactExtractionError(ResearchError):
    """Error during fact extraction or verification."""
    
    def __init__(self, message: str, fact_id: Optional[str] = None, state: Optional[Dict] = None):
        msg = f"Fact extraction error: {message}"
        if fact_id:
            msg = f"Fact extraction error for fact {fact_id}: {message}"
        super().__init__(msg, state)
        self.fact_id = fact_id


class RiskAssessmentError(ResearchError):
    """Error during risk assessment."""
    
    def __init__(self, message: str, category: Optional[str] = None, state: Optional[Dict] = None):
        msg = f"Risk assessment error: {message}"
        if category:
            msg = f"Risk assessment error in category {category}: {message}"
        super().__init__(msg, state)
        self.category = category


class ConfigurationError(ResearchError):
    """Error in pipeline configuration."""
    
    def __init__(self, message: str, config_key: Optional[str] = None):
        msg = f"Configuration error: {message}"
        if config_key:
            msg = f"Configuration error for '{config_key}': {message}"
        super().__init__(msg)
"""LLM utilities and model management."""

from typing import Dict, List, Optional
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI


MODEL_CONFIGS = {
    "gpt-4": {
        "class": ChatOpenAI,
        "kwargs": {
            "model_name": "gpt-4",
            "temperature": 0.2
        }
    },
    "gemini-pro": {
        "class": ChatGoogleGenerativeAI,
        "kwargs": {
            "model": "gemini-2.5-pro",
            "temperature": 0.6
        }
    },
    "gemini-lite": {
        "class": ChatGoogleGenerativeAI,
        "kwargs": {
            "model": "gemini-2.5-flash",
            "temperature": 0.6
        }
    },
    # ✅ New: OpenRouter GPT-OSS-20B Free model
    "gpt-oss-20b-free": {
        "class": ChatOpenAI,
        "kwargs": {
            "model_name": "openai/gpt-oss-20b:free",
            "temperature": 0.6,
            "base_url": "https://openrouter.ai/api/v1"
        }
    },
}


def get_model_by_name(model_name: str):
    """Get a language model instance by name."""
    if model_name not in MODEL_CONFIGS:
        raise ValueError(f"Unknown model: {model_name}")
    
    config = MODEL_CONFIGS[model_name]
    return config["class"](**config["kwargs"])


class ModelManager:
    """Manage model selection and fallback."""
    
    def __init__(self):
        self.primary_models = ["gemini-pro", "claude-2", "gpt-oss-20b-free"]
        self.fallback_models = ["gpt-4"]
        self._model_status = {
            model: True for model in self.primary_models + self.fallback_models
        }
    
    def get_available_model(self, preferred: Optional[str] = None) -> str:
        """Get an available model, with optional preference."""
        if preferred and self._model_status.get(preferred):
            return preferred
        
        # Try primary models first
        for model in self.primary_models:
            if self._model_status.get(model):
                return model
        
        # Try fallback models
        for model in self.fallback_models:
            if self._model_status.get(model):
                return model
        
        raise RuntimeError("No available models")
    
    def mark_model_error(self, model_name: str):
        """Mark a model as having an error."""
        self._model_status[model_name] = False

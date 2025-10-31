import os
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain_ollama import ChatOllama
# Load environment variables
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY") 
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY") 
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY") 

# --- LangChain LLM Clients ---

# OpenRouter or OpenAI via LangChain
def get_openai_llm(model_name: str = "gpt-4"):
    api_key = OPENROUTER_API_KEY or OPENAI_API_KEY
    if not api_key:
        raise RuntimeError("OpenAI or OpenRouter API key not set.")

    return  ChatOpenAI(
            model=model_name,
            api_key=OPENROUTER_API_KEY,
            base_url=OPENROUTER_BASE_URL,
            temperature=0.7,
        )

# Gemini (PaLM) via LangChain
def get_gemini_llm(model_name: str = "chat-bison"):
    if not GOOGLE_API_KEY:
        raise RuntimeError("Google API key not set.")
    api_key = OPENROUTER_API_KEY or OPENAI_API_KEY
    return ChatGoogleGenerativeAI(model="gemini-2.5-pro", temperature=0.2, google_api_key=GOOGLE_API_KEY)
    


# --- Utility Wrappers ---

def ask_openai(messages: list, model: str = "gpt-4") -> str:
    """
    Calls OpenRouter or OpenAI model via LangChain.
    messages: list of {"role": "user"/"assistant", "content": "..."}
    """
    chat = get_openai_llm(model_name=model)
    try:
        response = chat.invoke([HumanMessage(content=messages)])
        return response.content.strip()
    except Exception as e:
        print(f"[OpenAI via LangChain Error] {e}")
        return ""

def ask_gemini(prompt: str) -> str:
    """
    Calls Gemini (chat-bison) via LangChain.
    Assumes a simple single-turn prompt.
    """
    chat = get_gemini_llm()
    try:
        response = chat.invoke([HumanMessage(content=prompt)])
        return response.content.strip()
    except Exception as e:
        print(f"[Gemini via LangChain Error] {e}")
        return ""

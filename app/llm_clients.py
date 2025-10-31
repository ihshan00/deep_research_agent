import os
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain_ollama import ChatOllama
# Load environment variables
OPENROUTER_API_KEY = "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"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")  # fallback if OpenRouter is not used
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
GOOGLE_API_KEY = "AIzaSyAnKRBXMPjLMNxNS3z-FJJ89swtyBL8LtY"

# --- LangChain LLM Clients ---

# OpenRouter or OpenAI via LangChain
def get_openai_llm(model_name: str = "gpt-4"):
    api_key = OPENROUTER_API_KEY or OPENAI_API_KEY
    if not api_key:
        raise RuntimeError("OpenAI or OpenRouter API key not set.")

    return ChatOllama(
            model="qwen2.5:7b-instruct",  
            base_url="http://10.175.0.6:11434"  
        )

# Gemini (PaLM) via LangChain
def get_gemini_llm(model_name: str = "chat-bison"):
    # if not GOOGLE_API_KEY:
    #     raise RuntimeError("Google API key not set.")
    api_key = OPENROUTER_API_KEY or OPENAI_API_KEY
    # return ChatGoogleGenerativeAI(model=model_name, temperature=0.2, google_api_key=GOOGLE_API_KEY)
    # return  ChatOpenAI(
    #     model="openai/gpt-oss-20b:free",
    #     temperature=0.2,
    #     api_key=api_key,
    #     base_url=OPENROUTER_BASE_URL
    # )
    return ChatOllama(
            model="qwen2.5:7b-instruct",  
            base_url="http://10.175.0.6:11434"  
        )
    


# --- Utility Wrappers ---

def ask_openai(messages: list, model: str = "gpt-4") -> str:
    """
    Calls OpenRouter or OpenAI model via LangChain.
    messages: list of {"role": "user"/"assistant", "content": "..."}
    """
    chat = get_openai_llm(model_name=model)
    lc_messages = [
        HumanMessage(m["content"]) if m["role"] == "user" else AIMessage(m["content"])
        for m in messages
    ]
    try:
        response = chat.invoke(lc_messages)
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

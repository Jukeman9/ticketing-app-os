# core/llm_client.py
import os
import yaml
from openai import OpenAI
from typing import Optional, List, Dict, Any, Union, cast
from openai.types.chat import ChatCompletionMessageParam
import requests
from urllib.parse import urljoin
from core.config import get_config

# Load and validate configuration
try:
    config = get_config()
    # Load raw YAML config to access provider-specific settings
    with open("config.yaml", 'r') as f:
        yaml_config = yaml.safe_load(f)
    
    llm_config = yaml_config.get("llm", {})
    
    if config.llm:
        DEFAULT_PROVIDER = config.llm.provider
        # Get LiteLLM configuration
        litellm_cfg = llm_config.get("litellm", {})
        LITELLM_ENDPOINT = litellm_cfg.get("endpoint", "").rstrip("/")
        LITELLM_MODEL = litellm_cfg.get("model", "")
        LITELLM_API_KEY = os.getenv("LITELLM_API_KEY") or os.getenv("OPENAI_API_KEY")
        
        # Get OpenRouter configuration
        openrouter_cfg = llm_config.get("openrouter", {})
        OPENROUTER_ENDPOINT = openrouter_cfg.get("endpoint", "https://openrouter.ai/api/v1").rstrip("/")
        OPENROUTER_MODEL = openrouter_cfg.get("model", "z-ai/glm-4.5-air:free")
        OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
    else:
        raise RuntimeError("LLM configuration not found in config.yaml")
except Exception as e:
    raise RuntimeError(f"Failed to load LLM configuration: {e}")

# Initialize default OpenAI client
CURRENT_PROVIDER = DEFAULT_PROVIDER
CURRENT_ENDPOINT = LITELLM_ENDPOINT if DEFAULT_PROVIDER == "litellm" else OPENROUTER_ENDPOINT
CURRENT_API_KEY = LITELLM_API_KEY if DEFAULT_PROVIDER == "litellm" else OPENROUTER_API_KEY
CURRENT_MODEL = LITELLM_MODEL if DEFAULT_PROVIDER == "litellm" else OPENROUTER_MODEL

client = OpenAI(
    api_key=CURRENT_API_KEY,
    base_url=CURRENT_ENDPOINT
)

def set_provider(provider: str):
    """Switch between LLM providers at runtime."""
    global CURRENT_PROVIDER, CURRENT_ENDPOINT, CURRENT_API_KEY, CURRENT_MODEL, client
    global LITELLM_ENDPOINT, LITELLM_MODEL, LITELLM_API_KEY
    global OPENROUTER_ENDPOINT, OPENROUTER_MODEL, OPENROUTER_API_KEY
    
    if provider not in ["litellm", "openrouter"]:
        raise ValueError("Provider must be either 'litellm' or 'openrouter'")
    
    # Reload configuration to get latest settings
    try:
        # Load raw YAML config to access provider-specific settings
        with open("config.yaml", 'r') as f:
            yaml_config = yaml.safe_load(f)
        
        llm_config = yaml_config.get("llm", {})
        
        # Get LiteLLM configuration
        litellm_cfg = llm_config.get("litellm", {})
        LITELLM_ENDPOINT = litellm_cfg.get("endpoint", "").rstrip("/")
        LITELLM_MODEL = litellm_cfg.get("model", "")
        LITELLM_API_KEY = os.getenv("LITELLM_API_KEY") or os.getenv("OPENAI_API_KEY")
        
        # Get OpenRouter configuration
        openrouter_cfg = llm_config.get("openrouter", {})
        OPENROUTER_ENDPOINT = openrouter_cfg.get("endpoint", "https://openrouter.ai/api/v1").rstrip("/")
        OPENROUTER_MODEL = openrouter_cfg.get("model", "z-ai/glm-4.5-air:free")
        OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
    except Exception as e:
        raise RuntimeError(f"Failed to reload LLM configuration: {e}")
    
    CURRENT_PROVIDER = provider
    if provider == "litellm":
        CURRENT_ENDPOINT = LITELLM_ENDPOINT
        CURRENT_API_KEY = LITELLM_API_KEY
        CURRENT_MODEL = LITELLM_MODEL
    else:  # openrouter
        CURRENT_ENDPOINT = OPENROUTER_ENDPOINT
        CURRENT_API_KEY = OPENROUTER_API_KEY
        CURRENT_MODEL = OPENROUTER_MODEL
    
    # Reinitialize the client with new configuration
    client = OpenAI(
        api_key=CURRENT_API_KEY,
        base_url=CURRENT_ENDPOINT
    )

def get_models():
    """
    Return the configured model from config.yaml instead of loading from API.
    Returns a list with a single model string.
    """
    # Simply return the currently configured model
    return [CURRENT_MODEL]

def _call_llm(messages: List[ChatCompletionMessageParam], model: str, **kwargs) -> str:
    """
    Core call to the OpenAI-compatible chat completions endpoint.
    Accepts additional OpenAI parameters via kwargs.
    """
    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            **kwargs
        )
        return response.choices[0].message.content
    except (ConnectionError, TimeoutError) as e:
        raise RuntimeError(f"LLM connection failed: {e}")
    except Exception as e:
        raise RuntimeError(f"LLM request failed: {e}")

def draft(conversation: List[Dict[str, str]], model: Optional[str] = None, language: Optional[str] = None, **kwargs) -> str:
    """
    Generate a draft response.
    conversation: list of {"role":..., "content":...}
    model: override the default model.
    language: customer's language (e.g., 'en', 'de', 'fr'). If provided, response will be in this language.
    kwargs: additional OpenAI parameters.
    """
    model = model or CURRENT_MODEL
    if not model:
        raise RuntimeError("No LLM model specified for draft()")
    
    # Base system message
    system_message = (
        "You are an AI assistant for a ticketing system. "
        "The conversation below contains messages from different roles (customer, seller, internal). "
        "Internal messages are not visible to the customer. "
        "Suggest a helpful and appropriate response to the customer, taking into account all roles and internal notes."
    )
    
    # Add language instruction if specified
    if language and language != "en":
        language_names = {
            "de": "German",
            "fr": "French", 
            "es": "Spanish",
            "it": "Italian"
        }
        language_name = language_names.get(language, language.upper())
        system_message += f" IMPORTANT: The customer communicates in {language_name}, so your response must be written in {language_name}."
    
    conversation_str = "\n".join(f"{msg['role']}: {msg['content']}" for msg in conversation)
    messages = cast(List[ChatCompletionMessageParam], [
        {"role": "system", "content": system_message},
        {"role": "user", "content": conversation_str}
    ])
    return _call_llm(messages, model, **kwargs)

def translate(text: str, target_language: str = "English", model: Optional[str] = None, **kwargs) -> str:
    """
    Translate text via the chat endpoint using a system prompt.
    text: original text.
    target_language: language to translate to (default: English).
    model: override the default model.
    kwargs: additional OpenAI parameters.
    """
    model = model or CURRENT_MODEL
    if not model:
        raise RuntimeError("No LLM model specified for translate()")
    system_prompt = f"Translate the following text into {target_language}, preserving the original tone, meaning, and formatting. Only provide the translation, no explanations or additional text."
    messages = cast(List[ChatCompletionMessageParam], [
        {"role": "system", "content": system_prompt},
        {"role": "user",   "content": text}
    ])
    return _call_llm(messages, model, **kwargs)

def generate_summary(conversation: List[Dict[str, str]], language: str = "English", model: Optional[str] = None, **kwargs) -> str:
    """
    Generate a concise summary of a ticket conversation.
    conversation: list of {"role": str, "content": str} messages including internal notes.
    language: language for the summary (default: English).
    model: override the default model.
    kwargs: additional OpenAI parameters.
    """
    model = model or CURRENT_MODEL
    if not model:
        raise RuntimeError("No LLM model specified for generate_summary()")
    
    # Convert language code to full name if needed
    language_names = {
        "en": "English",
        "de": "German",
        "fr": "French",
        "es": "Spanish",
        "it": "Italian",
        "pt": "Portuguese",
        "zh": "Chinese",
        "ja": "Japanese",
        "ko": "Korean",
        "ru": "Russian",
        "ar": "Arabic",
        "hi": "Hindi",
        "nl": "Dutch",
        "pl": "Polish",
        "tr": "Turkish"
    }
    
    if language in language_names:
        language_name = language_names[language]
    elif language in language_names.values():
        language_name = language
    else:
        language_name = "English"
    
    system_prompt = f"""You are a support ticket summarizer. Create a concise 2-3 line summary of this ticket conversation.
Focus on: 
1. The main issue or request
2. Current status/resolution
3. Any important actions taken

Write the summary in {language_name}.
Be brief and factual. Include order IDs or product names if mentioned."""
    
    conversation_str = "\n".join(f"{msg['role']}: {msg['content']}" for msg in conversation)
    messages = cast(List[ChatCompletionMessageParam], [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": conversation_str}
    ])
    return _call_llm(messages, model, **kwargs)
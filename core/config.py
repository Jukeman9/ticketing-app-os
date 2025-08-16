# core/config.py
import os
import yaml
from typing import Dict, Any, Optional
from dataclasses import dataclass
from dotenv import load_dotenv
from core.logger import get_logger


logger = get_logger("ticketing.config")


@dataclass
class EmailConfig:
    """Email configuration settings."""
    imap_host: str
    imap_port: int
    smtp_host: str
    smtp_port: int
    imap_user: str
    imap_pass: str
    smtp_user: str
    smtp_pass: str


@dataclass
class LLMConfig:
    """LLM configuration settings."""
    provider: str
    endpoint: str
    model: str
    api_key: str


@dataclass
class AppConfig:
    """Application configuration."""
    alias_to_fetch: str
    poll_seconds: int
    db_path: str
    email: EmailConfig
    llm: LLMConfig


def validate_email_config(config: Dict[str, Any]) -> EmailConfig:
    """
    Validate email configuration section.
    
    Args:
        config: Email configuration dictionary
        
    Returns:
        Validated EmailConfig object
        
    Raises:
        ValueError: If configuration is invalid
    """
    required_fields = ["imap_host", "imap_port", "smtp_host", "smtp_port"]
    
    for field in required_fields:
        if field not in config:
            raise ValueError(f"Missing required email config field: {field}")
    
    # Validate port numbers
    for port_field in ["imap_port", "smtp_port"]:
        port = config[port_field]
        if not isinstance(port, int) or not (1 <= port <= 65535):
            raise ValueError(f"Invalid {port_field}: {port}. Must be integer between 1-65535")
    
    # Get credentials from environment
    imap_user = os.getenv("IMAP_USER")
    imap_pass = os.getenv("IMAP_PASS")
    smtp_user = os.getenv("SMTP_USER")
    smtp_pass = os.getenv("SMTP_PASS")
    
    if not imap_user:
        raise ValueError("IMAP_USER environment variable is required")
    if not imap_pass:
        raise ValueError("IMAP_PASS environment variable is required")
    if not smtp_user:
        raise ValueError("SMTP_USER environment variable is required")
    if not smtp_pass:
        raise ValueError("SMTP_PASS environment variable is required")
    
    return EmailConfig(
        imap_host=config["imap_host"],
        imap_port=config["imap_port"],
        smtp_host=config["smtp_host"],
        smtp_port=config["smtp_port"],
        imap_user=imap_user,
        imap_pass=imap_pass,
        smtp_user=smtp_user,
        smtp_pass=smtp_pass
    )


def validate_llm_config(config: Dict[str, Any]) -> LLMConfig:
    """
    Validate LLM configuration section.
    
    Args:
        config: LLM configuration dictionary
        
    Returns:
        Validated LLMConfig object
        
    Raises:
        ValueError: If configuration is invalid
    """
    # Check if we have provider configuration
    provider = config.get("provider", "litellm")
    if provider not in ["litellm", "openrouter"]:
        raise ValueError("LLM provider must be either 'litellm' or 'openrouter'")
    
    # Get provider-specific configuration
    if provider == "litellm":
        provider_config = config.get("litellm", {})
        env_key = os.getenv("LITELLM_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not env_key:
            raise ValueError("LITELLM_API_KEY or OPENAI_API_KEY environment variable is required")
    else:  # openrouter
        provider_config = config.get("openrouter", {})
        env_key = os.getenv("OPENROUTER_API_KEY")
        if not env_key:
            raise ValueError("OPENROUTER_API_KEY environment variable is required")
    
    endpoint = provider_config.get("endpoint")
    if not endpoint or not isinstance(endpoint, str):
        raise ValueError(f"LLM endpoint for {provider} must be a non-empty string")
    
    # Validate endpoint URL format
    if not (endpoint.startswith("http://") or endpoint.startswith("https://")):
        raise ValueError(f"LLM endpoint for {provider} must be a valid HTTP/HTTPS URL")
    
    model = provider_config.get("model")
    if not model or not isinstance(model, str):
        raise ValueError(f"LLM model for {provider} must be a non-empty string")
    
    return LLMConfig(
        provider=provider,
        endpoint=endpoint.rstrip("/"),
        model=model,
        api_key=env_key
    )


def load_and_validate_config(config_path: str = "config.yaml") -> AppConfig:
    """
    Load and validate application configuration.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Validated AppConfig object
        
    Raises:
        FileNotFoundError: If config file doesn't exist
        ValueError: If configuration is invalid
    """
    # Load environment variables
    load_dotenv(override=True)
    
    # Load YAML configuration
    try:
        with open(config_path, 'r') as f:
            yaml_config = yaml.safe_load(f)
    except FileNotFoundError:
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid YAML in configuration file: {e}")
    
    if not yaml_config:
        raise ValueError("Configuration file is empty")
    
    # Validate required top-level fields
    required_fields = ["email", "alias_to_fetch"]
    for field in required_fields:
        if field not in yaml_config:
            raise ValueError(f"Missing required config field: {field}")
    
    # Validate alias_to_fetch
    alias = yaml_config["alias_to_fetch"]
    if not alias or not isinstance(alias, str):
        raise ValueError("alias_to_fetch must be a non-empty string")
    
    # Validate poll_seconds (optional, default to 60)
    poll_seconds = yaml_config.get("poll_seconds", 60)
    if not isinstance(poll_seconds, int) or poll_seconds < 1:
        raise ValueError("poll_seconds must be a positive integer")
    
    # Validate db_path (optional, default to data/tickets.db)
    db_path = yaml_config.get("db_path", "data/tickets.db")
    if not db_path or not isinstance(db_path, str):
        raise ValueError("db_path must be a non-empty string")
    
    # Validate email configuration
    email_config = validate_email_config(yaml_config["email"])
    
    # Validate LLM configuration (optional)
    llm_config = None
    if "llm" in yaml_config:
        llm_config = validate_llm_config(yaml_config["llm"])
    else:
        logger.warning("No LLM configuration found - LLM features will not be available")
    
    logger.info("Configuration validation successful")
    
    return AppConfig(
        alias_to_fetch=alias,
        poll_seconds=poll_seconds,
        db_path=db_path,
        email=email_config,
        llm=llm_config
    )


def get_config() -> AppConfig:
    """
    Get validated application configuration.
    
    Returns:
        Validated AppConfig object
    """
    return load_and_validate_config()
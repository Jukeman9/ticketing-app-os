# core/logger.py
import logging
import sys
from typing import Optional


def setup_logger(name: str, level: str = "INFO") -> logging.Logger:
    """
    Set up structured logging for the application.
    
    Args:
        name: Logger name (usually __name__)
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    
    # Don't add handlers if they already exist (avoid duplicates)
    if logger.handlers:
        return logger
    
    # Set logging level
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    
    # Create console handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(logger.level)
    
    # Create formatter with structured output
    formatter = logging.Formatter(
        fmt='%(asctime)s | %(name)s | %(levelname)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    handler.setFormatter(formatter)
    
    # Add handler to logger
    logger.addHandler(handler)
    
    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Get or create a logger with the given name.
    
    Args:
        name: Logger name
        
    Returns:
        Logger instance
    """
    return setup_logger(name)


# Application-specific loggers
def get_imap_logger() -> logging.Logger:
    """Get logger for IMAP operations."""
    return get_logger("ticketing.imap")


def get_smtp_logger() -> logging.Logger:
    """Get logger for SMTP operations."""
    return get_logger("ticketing.smtp")


def get_llm_logger() -> logging.Logger:
    """Get logger for LLM operations."""
    return get_logger("ticketing.llm")


def get_db_logger() -> logging.Logger:
    """Get logger for database operations."""
    return get_logger("ticketing.db")


def get_app_logger() -> logging.Logger:
    """Get logger for main application."""
    return get_logger("ticketing.app")
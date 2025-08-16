# core/validation.py
import re
import html
from typing import Optional


def sanitize_email_content(content: str) -> str:
    """
    Sanitize email content to prevent XSS and other injection attacks.
    
    Args:
        content: Raw email content
        
    Returns:
        Sanitized content safe for storage and display
    """
    if not content:
        return ""
    
    # Limit content length
    max_length = 10000
    if len(content) > max_length:
        content = content[:max_length] + "... [content truncated]"
    
    # HTML escape to prevent XSS
    content = html.escape(content)
    
    # Remove potentially dangerous patterns
    # Remove script tags and their content
    content = re.sub(r'<script[^>]*>.*?</script>', '', content, flags=re.IGNORECASE | re.DOTALL)
    
    # Remove style tags and their content
    content = re.sub(r'<style[^>]*>.*?</style>', '', content, flags=re.IGNORECASE | re.DOTALL)
    
    # Remove javascript: URLs
    content = re.sub(r'javascript:', '', content, flags=re.IGNORECASE)
    
    # Remove on* event handlers
    content = re.sub(r'\s*on\w+\s*=\s*["\'][^"\']*["\']', '', content, flags=re.IGNORECASE)
    
    return content.strip()


def sanitize_parsed_content(content: str) -> str:
    """
    Sanitize parsed email content with lighter processing.
    Used for content that has already been parsed and cleaned.
    
    Args:
        content: Parsed email content
        
    Returns:
        Sanitized content safe for display
    """
    if not content:
        return ""
    
    # Limit content length
    max_length = 5000
    if len(content) > max_length:
        content = content[:max_length] + "... [content truncated]"
    
    # HTML escape for display safety
    content = html.escape(content)
    
    # Preserve line breaks for display
    content = content.replace('\n', '<br>')
    
    return content.strip()


def validate_email_address(email: str) -> bool:
    """
    Validate email address format.
    
    Args:
        email: Email address to validate
        
    Returns:
        True if valid, False otherwise
    """
    if not email or len(email) > 254:
        return False
    
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def sanitize_subject(subject: str) -> str:
    """
    Sanitize email subject line.
    
    Args:
        subject: Raw subject line
        
    Returns:
        Sanitized subject
    """
    if not subject:
        return ""
    
    # Limit subject length
    max_length = 200
    if len(subject) > max_length:
        subject = subject[:max_length] + "..."
    
    # Remove control characters and normalize whitespace
    subject = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', subject)
    subject = re.sub(r'\s+', ' ', subject)
    
    return subject.strip()


def validate_ticket_id(ticket_id: any) -> Optional[int]:
    """
    Validate and convert ticket ID to integer.
    
    Args:
        ticket_id: Ticket ID to validate
        
    Returns:
        Valid integer ticket ID or None
    """
    try:
        tid = int(ticket_id)
        if tid > 0:
            return tid
    except (ValueError, TypeError):
        pass
    return None
# core/email_parser.py
import re
import html
from typing import Dict, Optional, Tuple
from dataclasses import dataclass


@dataclass
class ParsedEmail:
    """Structured representation of parsed email content."""
    subject: str
    customer_message: str
    order_id: Optional[str] = None
    product_name: Optional[str] = None
    product_asin: Optional[str] = None
    platform: str = "email"
    original_content: str = ""
    sender_type: str = "customer"  # customer, marketplace, system
    provider_type: str = "email"  # email, amazon_marketplace, ebay, etsy, shopify, etc.


class EmailParser:
    """Enhanced email parser for various marketplace and email formats."""
    
    # Amazon marketplace patterns
    AMAZON_ORDER_PATTERN = r'#\s*([0-9-]{15,20}):'
    AMAZON_ASIN_PATTERN = r'\[ASIN:\s*([A-Z0-9]{10})\]'
    AMAZON_MESSAGE_DELIMITER = r'------------- Message:\s*-------------\s*(.*?)\s*------------- End message -------------'
    
    # Content cleaning patterns
    SURVEY_LINKS_PATTERN = r'Was this email helpful\?.*?(?=\n-|$)'
    NO_RESPONSE_PATTERN = r'No Response Needed https://.*?(?=\n|$)'
    REPORT_ACTIVITY_PATTERN = r'Report questionable activity https://.*?(?=\n|$)'
    AMAZON_FOOTER_PATTERN = r'-{20,}.*?Copyright.*?SPC-EU.*'
    HTML_ENTITIES_PATTERN = r'&[a-zA-Z0-9#]+;'
    
    def __init__(self):
        self.patterns = self._compile_patterns()
        self.provider_patterns = self._compile_provider_patterns()
    
    def _compile_patterns(self) -> Dict[str, re.Pattern]:
        """Pre-compile regex patterns for better performance."""
        return {
            'amazon_order': re.compile(self.AMAZON_ORDER_PATTERN),
            'amazon_asin': re.compile(self.AMAZON_ASIN_PATTERN),
            'amazon_message': re.compile(self.AMAZON_MESSAGE_DELIMITER, re.DOTALL | re.IGNORECASE),
            'survey_links': re.compile(self.SURVEY_LINKS_PATTERN, re.DOTALL | re.IGNORECASE),
            'no_response': re.compile(self.NO_RESPONSE_PATTERN, re.IGNORECASE),
            'report_activity': re.compile(self.REPORT_ACTIVITY_PATTERN, re.IGNORECASE),
            'amazon_footer': re.compile(self.AMAZON_FOOTER_PATTERN, re.DOTALL | re.IGNORECASE),
            'html_entities': re.compile(self.HTML_ENTITIES_PATTERN)
        }
    
    def _compile_provider_patterns(self) -> Dict[str, Dict]:
        """Pre-compile provider detection patterns for future use."""
        return {
            'ebay': {
                'domains': ['ebay.com', 'ebay.co.uk', 'ebay.de', 'ebay.fr'],
                'indicators': ['Item number:', 'Transaction ID:', 'eBay item'],
                'order_pattern': re.compile(r'Item number:\s*(\d{10,13})')
            },
            'etsy': {
                'domains': ['etsy.com'],
                'indicators': ['Order #', 'Receipt #', 'Transaction ID'],
                'order_pattern': re.compile(r'Order #(\d{10,})')
            },
            'shopify': {
                'domains': ['shopify.com', 'myshopify.com'],
                'indicators': ['Order #', 'Order Name #'],
                'order_pattern': re.compile(r'Order #(\d{4,})')
            }
        }
    
    def parse(self, content: str, subject: str = "", sender: str = "") -> ParsedEmail:
        """
        Parse email content and extract structured information.
        
        Args:
            content: Raw email content
            subject: Email subject line
            sender: Sender email address
            
        Returns:
            ParsedEmail object with extracted information
        """
        if not content:
            return ParsedEmail(
                subject=subject or f"Email from {sender}",
                customer_message="",
                original_content=content
            )
        
        # Detect email type and parse accordingly
        if self._is_amazon_marketplace(content, sender):
            return self._parse_amazon_email(content, subject, sender)
        else:
            return self._parse_generic_email(content, subject, sender)
    
    def _is_amazon_marketplace(self, content: str, sender: str) -> bool:
        """Detect if email is from Amazon marketplace."""
        amazon_indicators = [
            'marketplace.amazon' in sender.lower(),
            'amazon.com' in sender.lower(),
            'You have received a message.' in content,
            'sellercentral.amazon' in content.lower(),
            '[ASIN:' in content
        ]
        return any(amazon_indicators)
    
    def detect_provider_type(self, content: str, sender: str) -> str:
        """Detect the email provider type based on sender and content patterns."""
        sender_lower = sender.lower()
        
        # Check for Amazon
        if self._is_amazon_marketplace(content, sender):
            return "amazon_marketplace"
        
        # Check for other providers (prepared for future implementation)
        for provider_name, provider_info in self.provider_patterns.items():
            # Check domain match
            if any(domain in sender_lower for domain in provider_info['domains']):
                return provider_name
            # Check content indicators
            if any(indicator in content for indicator in provider_info['indicators']):
                return provider_name
        
        # Default to generic email
        return "email"
    
    def _parse_amazon_email(self, content: str, subject: str, sender: str) -> ParsedEmail:
        """Parse Amazon marketplace email format."""
        parsed = ParsedEmail(
            subject=subject or f"Amazon Marketplace Email from {sender}",
            customer_message="",
            platform="amazon_marketplace",
            provider_type="amazon_marketplace",
            original_content=content
        )
        
        # Extract order ID
        order_match = self.patterns['amazon_order'].search(content)
        if order_match:
            parsed.order_id = order_match.group(1)
        
        # Extract ASIN
        asin_match = self.patterns['amazon_asin'].search(content)
        if asin_match:
            parsed.product_asin = asin_match.group(1)
        
        # Extract product name (between order ID and ASIN)
        if parsed.order_id:
            product_section = content.split(f"# {parsed.order_id}:")[1].split("------------- Message:")[0]
            # Clean product line - remove numbering and ASIN
            product_line = product_section.strip().split('\n')[0]
            product_line = re.sub(r'^\d+\s*/\s*', '', product_line)  # Remove "1 / "
            product_line = re.sub(r'\s*\[ASIN:.*?\]', '', product_line)  # Remove ASIN
            parsed.product_name = product_line.strip()
        
        # Extract customer message
        message_match = self.patterns['amazon_message'].search(content)
        if message_match:
            raw_message = message_match.group(1).strip()
            parsed.customer_message = self._clean_message_content(raw_message)
        else:
            # Fallback: look for message after "Message:" marker
            if "Message:" in content:
                parts = content.split("Message:")
                if len(parts) > 1:
                    raw_message = parts[1].split("Was this email helpful?")[0]
                    raw_message = raw_message.split("------------- End message")[0]
                    parsed.customer_message = self._clean_message_content(raw_message)
        
        return parsed
    
    def _parse_generic_email(self, content: str, subject: str, sender: str) -> ParsedEmail:
        """Parse generic email format."""
        # For generic emails, the entire content is considered the customer message
        cleaned_content = self._clean_generic_email(content)
        
        return ParsedEmail(
            subject=subject or f"Email from {sender}",
            customer_message=cleaned_content,
            platform="email",
            original_content=content
        )
    
    def _clean_message_content(self, message: str) -> str:
        """Clean extracted customer message content."""
        if not message:
            return ""
        
        # HTML entity decoding
        message = html.unescape(message)
        
        # Remove extra whitespace and normalize
        message = re.sub(r'\s+', ' ', message)
        message = message.strip()
        
        return message
    
    def _clean_generic_email(self, content: str) -> str:
        """Clean generic email content."""
        # Remove common email signatures and footers
        content = re.sub(r'\n--+\s*\n.*', '', content, flags=re.DOTALL)  # Signature marker
        content = re.sub(r'\nSent from.*', '', content, flags=re.IGNORECASE)  # Mobile signatures
        
        # HTML entity decoding
        content = html.unescape(content)
        
        # Normalize whitespace
        content = re.sub(r'\n\s*\n\s*\n', '\n\n', content)  # Reduce multiple newlines
        content = re.sub(r'[ \t]+', ' ', content)  # Normalize spaces
        
        return content.strip()
    
    def get_display_summary(self, parsed: ParsedEmail) -> Dict[str, str]:
        """Generate a display-friendly summary of parsed email."""
        summary = {
            "platform": parsed.platform.replace("_", " ").title(),
            "message": parsed.customer_message or "No message content",
        }
        
        if parsed.order_id:
            summary["order_id"] = parsed.order_id
        
        if parsed.product_name:
            summary["product"] = parsed.product_name
        
        if parsed.product_asin:
            summary["asin"] = parsed.product_asin
        
        return summary
    
    def reparse_existing_content(self, content: str, subject: str = "", sender: str = "") -> Tuple[str, Dict]:
        """
        Reparse existing email content and return clean message + metadata.
        Used for migrating existing database entries.
        """
        parsed = self.parse(content, subject, sender)
        
        metadata = {
            "order_id": parsed.order_id,
            "product_name": parsed.product_name,
            "product_asin": parsed.product_asin,
            "platform": parsed.platform,
            "sender_type": parsed.sender_type
        }
        
        # Remove None values
        metadata = {k: v for k, v in metadata.items() if v is not None}
        
        return parsed.customer_message, metadata


# Create global parser instance
email_parser = EmailParser()


def parse_email_content(content: str, subject: str = "", sender: str = "") -> ParsedEmail:
    """Convenience function for parsing email content."""
    return email_parser.parse(content, subject, sender)


def clean_existing_email(content: str, subject: str = "", sender: str = "") -> Tuple[str, Dict]:
    """Convenience function for cleaning existing email content."""
    return email_parser.reparse_existing_content(content, subject, sender)
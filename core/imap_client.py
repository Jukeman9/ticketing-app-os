import time
import email.utils
from imap_tools.mailbox import MailBox
from imap_tools.query import AND
from imap_tools.consts import MailMessageFlags
from core import db, llm_client
from core.smtp_client import auto_ack
from core.autoreplies import AUTOREPLIES, extract_lang_code
from core.validation import sanitize_email_content, validate_email_address
from core.email_parser import parse_email_content
from core.retry import retry_on_exception
from core.logger import get_imap_logger
from core.config import get_config
from core.threading_utils import start_daemon_thread

# Load and validate configuration
try:
    config = get_config()
    IMAP_USER = config.email.imap_user
    IMAP_PASS = config.email.imap_pass
    IMAP_HOST = config.email.imap_host
    IMAP_PORT = config.email.imap_port
    ALIAS = config.alias_to_fetch
    INTERVAL = config.poll_seconds
except Exception as e:
    print(f"Configuration error: {e}")
    raise SystemExit(1)

logger = get_imap_logger()
logger.info(f"Poller starting for user {IMAP_USER}, alias filter '{ALIAS}', interval {INTERVAL}s")


def _normalize(addr: str) -> str:
    return email.utils.parseaddr(addr)[1].lower()


@retry_on_exception(
    max_retries=3,
    delay=2.0,
    backoff=2.0,
    exceptions=(ConnectionError, TimeoutError, OSError)
)
def poll_once():
    logger.info(f"Connecting to {IMAP_HOST}:{IMAP_PORT}")
    with MailBox(IMAP_HOST, IMAP_PORT).login(IMAP_USER, IMAP_PASS, "INBOX") as mbox:
        mbox.folder.list()  # fetch but do not print
        logger.debug("Folders listed")
        
        # Fetch unseen messages where TO contains the base alias
        # This will catch customerservice@luxin.shop and customerservice+de@luxin.shop etc.
        logger.info(f"Fetching unseen messages TO {ALIAS} (including language variants)")
        
        # We need to check unseen messages and filter by our alias
        for msg in mbox.fetch(AND(seen=False)):
            # Check if the message is for our alias (with or without language suffix)
            to_addresses = msg.to if isinstance(msg.to, (list, tuple)) else [msg.to] if msg.to else []
            
            # Check if any TO address matches our alias (base or with + suffix)
            is_for_us = False
            base_alias = ALIAS.lower()
            base_alias_prefix = base_alias.rsplit('@', 1)[0]  # Get the part before @
            base_alias_domain = base_alias.rsplit('@', 1)[1] if '@' in base_alias else ''
            
            for to_addr in to_addresses:
                if to_addr:
                    to_lower = to_addr.lower()
                    # Check exact match or match with + suffix (e.g., customerservice+de@luxin.shop)
                    if to_lower == base_alias or \
                       (to_lower.startswith(base_alias_prefix + '+') and to_lower.endswith('@' + base_alias_domain)):
                        is_for_us = True
                        break
            
            if not is_for_us:
                continue
                
            logger.info(f"New message UID={msg.uid} From={msg.from_} To={msg.to} Subject={msg.subject}")
            sender = _normalize(msg.from_)
            
            # Validate sender email
            if not validate_email_address(sender):
                logger.warning(f"Invalid sender email format: {sender}")
                continue
            # Extract reply-to and to fields
            reply_to = None
            if msg.reply_to:
                reply_to = _normalize(msg.reply_to[0]) if isinstance(msg.reply_to, (list, tuple)) else _normalize(msg.reply_to)
            to_addr = None
            if msg.to:
                to_addr = _normalize(msg.to[0]) if isinstance(msg.to, (list, tuple)) else _normalize(msg.to)
            # Language detection for auto-reply
            lang_code = extract_lang_code(msg.to[0] if isinstance(msg.to, (list, tuple)) else msg.to) if msg.to else None
            lang_code = lang_code if isinstance(lang_code, str) and lang_code in AUTOREPLIES else "en"
            auto_reply_msg = AUTOREPLIES[lang_code]
            
            # Parse email content
            body = msg.text or msg.html or ""
            sanitized_body = sanitize_email_content(body)
            parsed_email = parse_email_content(sanitized_body, msg.subject or "", sender)
            
            # Check for existing ticket based on order_id or subject
            existing_ticket_id = None
            
            # First, try to find by order_id if available
            if parsed_email.order_id:
                existing_ticket_id = db.find_ticket_by_order_id(parsed_email.order_id, sender)
                if existing_ticket_id:
                    logger.info(f"Found existing ticket #{existing_ticket_id} for order {parsed_email.order_id}")
            
            # If no order_id match, try subject-based threading
            if not existing_ticket_id and parsed_email.subject:
                existing_ticket_id = db.find_ticket_by_subject_and_sender(parsed_email.subject, sender)
                if existing_ticket_id:
                    logger.info(f"Found existing ticket #{existing_ticket_id} for subject threading")
            
            # If existing ticket found, add message to it
            if existing_ticket_id:
                tid = existing_ticket_id
                # Add the new message to the existing ticket
                db.add_message(tid, "customer", parsed_email.customer_message or sanitized_body)
                # Set ticket status to "new" to indicate customer has replied and needs attention
                current_status = db.get_status(tid)
                if current_status != "new":  # Only update if not already new
                    db.set_status(tid, "new")
                    logger.info(f"Updated ticket #{tid} status to 'new' due to customer reply")
            else:
                # Create new ticket if no existing match found
                email_date = msg.date.isoformat() if msg.date else None
                tid = db.add_ticket(
                    platform=parsed_email.platform,
                    source_addr=sender,
                    reply_to=reply_to,
                    to_addr=to_addr,
                    subject=parsed_email.subject,
                    order_id=parsed_email.order_id,
                    product_name=parsed_email.product_name,
                    product_asin=parsed_email.product_asin,
                    parsed_content=parsed_email.customer_message,
                    email_date=email_date,
                    provider_type=parsed_email.provider_type,
                    language=lang_code
                )
                
                # Store both original and parsed content as messages
                db.add_message(tid, "customer", parsed_email.customer_message or sanitized_body)
                logger.info(f"Created new ticket #{tid} for {sender}")
            def generate_and_store_draft(ticket_id, language_code):
                try:
                    convo = db.conversation(ticket_id)
                    draft = llm_client.draft(convo, language=language_code)  # Use language from email alias
                    db.set_draft(ticket_id, draft)
                    logger.info(f"Generated draft for ticket {ticket_id} in language {language_code}")
                except Exception as e:
                    logger.error(f"Failed to generate draft for ticket {ticket_id}: {e}")
            
            def generate_and_store_summary(ticket_id, language_code):
                try:
                    convo = db.conversation(ticket_id)
                    # Use English for summary by default (user can select different language in UI)
                    summary = llm_client.generate_summary(convo, language="English")
                    db.set_summary(ticket_id, summary)
                    logger.info(f"Generated summary for ticket {ticket_id}")
                except Exception as e:
                    logger.error(f"Failed to generate summary for ticket {ticket_id}: {e}")
            
            start_daemon_thread(
                target=generate_and_store_draft,
                args=(tid, lang_code),
                name=f"draft-generator-{tid}"
            )
            
            # Generate summary for new tickets
            if not existing_ticket_id:
                start_daemon_thread(
                    target=generate_and_store_summary,
                    args=(tid, lang_code),
                    name=f"summary-generator-{tid}"
                )
            
            # Only send auto-acknowledgment for new tickets
            if not existing_ticket_id:
                auto_ack(sender, msg, auto_reply_msg)
            
            # mark as seen
            if msg.uid:
                mbox.flag(str(msg.uid), MailMessageFlags.SEEN, True)
        logger.info("Poll complete")


def run():
    try:
        while True:
            poll_once()
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        logger.info("Poller stopped by user")


if __name__ == "__main__":
    # Initialize database before starting the poller
    db.init_db()
    db.migrate_db()
    run()

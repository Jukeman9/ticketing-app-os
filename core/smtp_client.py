import smtplib
from email.message import EmailMessage
from core import db
from core import llm_client
from core.retry import retry_on_exception, circuit_breaker
from core.logger import get_smtp_logger
from core.threading_utils import start_daemon_thread

# ─── Load and validate config ─────────────────────────
from core.config import get_config

try:
    config = get_config()
    USER = config.email.smtp_user
    PASS = config.email.smtp_pass
    HOST = config.email.smtp_host
    PORT = config.email.smtp_port
except Exception as e:
    print(f"Configuration error: {e}")
    raise SystemExit(1)

@retry_on_exception(
    max_retries=3,
    delay=1.0,
    backoff=2.0,
    exceptions=(smtplib.SMTPException, ConnectionError, TimeoutError)
)
@circuit_breaker(failure_threshold=5, reset_timeout=300.0)
def _send(to_addr: str, subject: str, plain: str, in_reply_to: str = None):
    logger = get_smtp_logger()
    logger.info(f"Sending to {to_addr!r} subject={subject!r}")
    msg = EmailMessage()
    msg["From"] = str(USER)
    msg["To"] = str(to_addr)
    # Clean subject line by removing newlines and carriage returns
    clean_subject = str(subject).replace('\r', '').replace('\n', ' ').strip()
    msg["Subject"] = clean_subject
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = in_reply_to
    msg.set_content(str(plain))
    try:
        with smtplib.SMTP_SSL(HOST, PORT) as s:
            s.login(USER, PASS)
            s.send_message(msg)
        logger.info(f"Sent to {to_addr!r} subject={subject!r}")
    except smtplib.SMTPException as e:
        logger.error(f"SMTP ERROR sending to {to_addr!r} subject={subject!r}: {e}")
    except (ConnectionError, TimeoutError) as e:
        logger.error(f"CONNECTION ERROR sending to {to_addr!r} subject={subject!r}: {e}")
    except Exception as e:
        logger.error(f"UNEXPECTED ERROR sending to {to_addr!r} subject={subject!r}: {e}")

def auto_ack(to_addr: str, orig_msg, auto_reply_msg=None):
    # pull Message-ID header if present
    msg_id = orig_msg.headers.get("Message-ID")
    _send(
        str(to_addr) if to_addr is not None else "",
        f"Re: {str(orig_msg.subject) if orig_msg.subject is not None else ''}",
        auto_reply_msg if auto_reply_msg is not None else "Thanks for contacting us! We’ve received your message and will respond shortly.",
        in_reply_to=msg_id if msg_id is not None else ""
    )

def agent_reply(ticket_id: int, to_addr: str, draft: str, in_reply_to: str = None):
    logger = get_smtp_logger()
    logger.info(f"agent_reply called: ticket_id={ticket_id}, to_addr={to_addr!r}")
    _send(str(to_addr) if to_addr is not None else "", f"Re: your ticket #{ticket_id}", str(draft) if draft is not None else "", in_reply_to if in_reply_to is not None else "")
    db.add_message(ticket_id, "seller", draft)
    db.set_status(ticket_id, "resolved")
    def generate_and_store_draft(ticket_id):
        try:
            convo = db.conversation(ticket_id)
            draft = llm_client.draft(convo)  # Use default configured model
            db.set_draft(ticket_id, draft)
            logger = get_smtp_logger()
            logger.info(f"Generated draft for ticket {ticket_id} after reply")
        except Exception as e:
            logger = get_smtp_logger()
            logger.error(f"Failed to generate draft for ticket {ticket_id}: {e}")
    
    start_daemon_thread(
        target=generate_and_store_draft,
        args=(ticket_id,),
        name=f"draft-generator-reply-{ticket_id}"
    )

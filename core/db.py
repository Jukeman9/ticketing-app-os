import sqlite3, os
from .validation import validate_ticket_id

DB_PATH = os.getenv("DB_PATH", "data/tickets.db")

DDL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS tickets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  platform    TEXT NOT NULL,
  source_addr TEXT NOT NULL,
  status      TEXT NOT NULL,
  draft       TEXT,
  reply_to    TEXT,
  to_addr     TEXT,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  ticket_id  INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
  role       TEXT NOT NULL,
  content    TEXT NOT NULL,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);
"""

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(DDL)

def migrate_db():
    with sqlite3.connect(DB_PATH) as conn:
        # Add reply_to column if it doesn't exist
        try:
            conn.execute("ALTER TABLE tickets ADD COLUMN reply_to TEXT;")
        except sqlite3.OperationalError:
            pass
        # Add to_addr column if it doesn't exist
        try:
            conn.execute("ALTER TABLE tickets ADD COLUMN to_addr TEXT;")
        except sqlite3.OperationalError:
            pass
        # Add email metadata columns
        try:
            conn.execute("ALTER TABLE tickets ADD COLUMN subject TEXT;")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE tickets ADD COLUMN order_id TEXT;")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE tickets ADD COLUMN product_name TEXT;")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE tickets ADD COLUMN product_asin TEXT;")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE tickets ADD COLUMN parsed_content TEXT;")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE tickets ADD COLUMN email_date DATETIME;")
        except sqlite3.OperationalError:
            pass
        # Add provider_type column for multi-provider support
        try:
            conn.execute("ALTER TABLE tickets ADD COLUMN provider_type TEXT DEFAULT 'email';")
        except sqlite3.OperationalError:
            pass
        # Add language column for language detection from email alias
        try:
            conn.execute("ALTER TABLE tickets ADD COLUMN language TEXT DEFAULT 'en';")
        except sqlite3.OperationalError:
            pass
        # Add summary column for AI-generated ticket summaries
        try:
            conn.execute("ALTER TABLE tickets ADD COLUMN summary TEXT;")
        except sqlite3.OperationalError:
            pass

def add_ticket(platform, source_addr, reply_to=None, to_addr=None, subject=None, order_id=None, product_name=None, product_asin=None, parsed_content=None, email_date=None, provider_type=None, language=None):
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """INSERT INTO tickets(platform,source_addr,status,reply_to,to_addr,subject,order_id,product_name,product_asin,parsed_content,email_date,provider_type,language) 
               VALUES(?,?,'new',?,?,?,?,?,?,?,?,?,?)""",
            (platform, source_addr, reply_to, to_addr, subject, order_id, product_name, product_asin, parsed_content, email_date, provider_type or 'email', language or 'en')
        )
        return cur.lastrowid

def add_message(ticket_id, role, content):
    # Validate inputs
    validated_tid = validate_ticket_id(ticket_id)
    if validated_tid is None:
        raise ValueError(f"Invalid ticket ID: {ticket_id}")
    
    if role not in ["customer", "seller", "internal"]:
        raise ValueError(f"Invalid role: {role}")
    
    if not content or len(content.strip()) == 0:
        raise ValueError("Message content cannot be empty")
    
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO messages(ticket_id,role,content) VALUES(?,?,?)",
            (validated_tid, role, content)
        )

def set_status(ticket_id, status):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE tickets SET status=? WHERE id=?",
            (status, ticket_id)
        )

def list_by_status(status):
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT id, source_addr, created_at FROM tickets WHERE status=? ORDER BY created_at DESC",
            (status,)
        )
        return cur.fetchall()

def conversation(ticket_id):
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT role, content FROM messages WHERE ticket_id=? ORDER BY id",
            (ticket_id,)
        )
        # Return as list of dicts for consistency
        return [
            {"role": role, "content": content}
            for role, content in cur.fetchall()
        ]

def set_draft(ticket_id, draft):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE tickets SET draft=? WHERE id=?",
            (draft, ticket_id)
        )

def get_draft(ticket_id):
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT draft FROM tickets WHERE id=?",
            (ticket_id,)
        )
        row = cur.fetchone()
        return row[0] if row else None

def set_summary(ticket_id, summary):
    """Set AI-generated summary for a ticket."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE tickets SET summary=? WHERE id=?",
            (summary, ticket_id)
        )

def get_summary(ticket_id):
    """Get AI-generated summary for a ticket."""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT summary FROM tickets WHERE id=?",
            (ticket_id,)
        )
        row = cur.fetchone()
        return row[0] if row else None

def get_status(ticket_id):
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("SELECT status FROM tickets WHERE id=?", (ticket_id,))
        row = cur.fetchone()
        return row[0] if row else "new"

def get_reply_address(ticket_id):
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("SELECT reply_to, to_addr, source_addr FROM tickets WHERE id=?", (ticket_id,))
        row = cur.fetchone()
        if row:
            reply_to, to_addr, source_addr = row
            # Priority: reply_to (if specified) > source_addr (sender) > to_addr (fallback)
            # Never use to_addr as primary since it's usually our own alias
            return reply_to or source_addr or to_addr
        return None

def get_ticket_metadata(ticket_id):
    """Get email metadata for a ticket."""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT subject, order_id, product_name, product_asin, parsed_content, source_addr, created_at, email_date, provider_type, language FROM tickets WHERE id=?", 
            (ticket_id,)
        )
        row = cur.fetchone()
        if row:
            subject, order_id, product_name, product_asin, parsed_content, source_addr, created_at, email_date, provider_type, language = row
            return {
                "subject": subject,
                "order_id": order_id,
                "product_name": product_name,
                "product_asin": product_asin,
                "parsed_content": parsed_content,
                "source_addr": source_addr,
                "created_at": created_at,
                "email_date": email_date,
                "provider_type": provider_type or "email",
                "language": language or "en"
            }
        return None

def update_ticket_metadata(ticket_id, subject=None, order_id=None, product_name=None, product_asin=None, parsed_content=None):
    """Update email metadata for an existing ticket."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """UPDATE tickets 
               SET subject=COALESCE(?,subject), order_id=COALESCE(?,order_id), 
                   product_name=COALESCE(?,product_name), product_asin=COALESCE(?,product_asin),
                   parsed_content=COALESCE(?,parsed_content)
               WHERE id=?""",
            (subject, order_id, product_name, product_asin, parsed_content, ticket_id)
        )

def find_ticket_by_order_id(order_id, source_addr):
    """Find an existing non-resolved ticket with the same order_id and source address."""
    if not order_id:
        return None
    
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """SELECT id FROM tickets 
               WHERE order_id=? AND source_addr=? AND status != 'resolved'
               ORDER BY created_at DESC LIMIT 1""",
            (order_id, source_addr.lower())
        )
        row = cur.fetchone()
        return row[0] if row else None

def find_ticket_by_subject_and_sender(subject, source_addr):
    """Find an existing non-resolved ticket with similar subject from the same sender."""
    if not subject:
        return None
    
    # Clean subject for matching (remove Re:, Fwd:, etc.)
    clean_subject = subject.strip()
    for prefix in ['Re:', 'RE:', 'Fwd:', 'FWD:', 'Fw:', 'FW:']:
        if clean_subject.startswith(prefix):
            clean_subject = clean_subject[len(prefix):].strip()
    
    with sqlite3.connect(DB_PATH) as conn:
        # Look for tickets with matching cleaned subject
        cur = conn.execute(
            """SELECT id FROM tickets 
               WHERE source_addr=? AND status != 'resolved'
               AND (subject LIKE ? OR subject LIKE ? OR subject LIKE ? OR subject = ?)
               ORDER BY created_at DESC LIMIT 1""",
            (source_addr.lower(), 
             f'%{clean_subject}%',
             f'Re: {clean_subject}',
             f'Fwd: {clean_subject}',
             clean_subject)
        )
        row = cur.fetchone()
        return row[0] if row else None

def get_message_count(ticket_id):
    """Get the number of messages in a ticket."""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "SELECT COUNT(*) FROM messages WHERE ticket_id=?",
            (ticket_id,)
        )
        row = cur.fetchone()
        return row[0] if row else 0

def get_ticket_language(ticket_id):
    """Get the detected language for a ticket."""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("SELECT language FROM tickets WHERE id=?", (ticket_id,))
        row = cur.fetchone()
        return row[0] if row else "en"

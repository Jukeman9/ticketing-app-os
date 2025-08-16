# app/main.py
import streamlit as st
import yaml
import datetime
from streamlit_autorefresh import st_autorefresh
from core import db, llm_client, smtp_client
from core.statuses import STATUSES
from core.threading_utils import start_daemon_thread
from core.logger import get_app_logger
from core.config import get_config
from core.validation import sanitize_parsed_content

# Load config
cfg = yaml.safe_load(open("config.yaml"))
config = get_config()
st.set_page_config(page_title="Support Tickets", layout="wide")

# Initialize database if it doesn't exist
db.init_db()
db.migrate_db()

# Add custom CSS for overlay translate button and other styling
st.markdown("""
<style>
    .message-container {
        position: relative;
        background: var(--bg-color);
        padding: 12px;
        border-radius: 8px;
        margin: 8px 0;
        border-left: 4px solid #ddd;
    }
    
    .translate-btn-wrapper {
        position: absolute;
        top: 8px;
        right: 8px;
        z-index: 10;
    }
    
    .stButton > button {
        background: rgba(255, 255, 255, 0.95);
        border: 1px solid #ddd;
        padding: 2px 6px;
        font-size: 16px;
        min-height: auto;
        height: 28px;
        transition: all 0.2s ease;
    }
    
    .stButton > button:hover {
        background: #fff;
        box-shadow: 0 2px 4px rgba(0,0,0,0.15);
        transform: translateY(-1px);
    }
    
    .message-header {
        font-weight: bold;
        margin-bottom: 8px;
    }
    
    .message-content {
        font-size: 14px;
        line-height: 1.4;
    }
    
    /* Sidebar width control styling */
    .sidebar-control {
        padding: 8px;
        background: #f0f2f6;
        border-radius: 4px;
        margin-bottom: 10px;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state for auto-refresh settings
if "auto_refresh_enabled" not in st.session_state:
    st.session_state.auto_refresh_enabled = True
if "refresh_interval_seconds" not in st.session_state:
    st.session_state.refresh_interval_seconds = 10  # Default 10 seconds

# Sidebar: status + provider + model picker
status = st.sidebar.selectbox("Ticket Status", ["new", "in_progress", "resolved"])

# Get current ticket count before refresh
if "prev_ticket_count" not in st.session_state:
    st.session_state.prev_ticket_count = {}

# Store previous ticket counts for each status
prev_count = st.session_state.prev_ticket_count.get(status, 0)

# Fetch tickets
tickets = db.list_by_status(status)
current_count = len(tickets)

# Check for new tickets
new_tickets_added = current_count > prev_count
st.session_state.prev_ticket_count[status] = current_count

# Show notification for new tickets
if new_tickets_added and prev_count > 0:  # Don't show on first load
    st.toast(f"🆕 {current_count - prev_count} new ticket(s) in {status} status!", icon="🎉")

# LLM Provider selection
if config.llm:
    # Initialize session state for provider
    if "current_provider" not in st.session_state:
        st.session_state.current_provider = config.llm.provider
    
    current_provider = st.sidebar.radio(
        "LLM Provider",
        ["litellm", "openrouter"],
        index=0 if st.session_state.current_provider == "litellm" else 1
    )
    
    # Switch provider if needed
    if current_provider != st.session_state.current_provider:
        try:
            llm_client.set_provider(current_provider)
            st.session_state.current_provider = current_provider
            st.sidebar.success(f"Switched to {current_provider} provider")
        except Exception as e:
            st.sidebar.error(f"Failed to switch provider: {e}")
            current_provider = st.session_state.current_provider
    
    # Get the configured model for the current provider
    models = llm_client.get_models()
    model = models[0] if models else None
    
    # Display the configured model
    st.sidebar.markdown(f"**Configured Model:** {model}")
else:
    current_provider = None
    model = None
    st.sidebar.warning("LLM configuration not found. AI features disabled.")

# Settings section in sidebar
st.sidebar.markdown("### Settings")

# Auto-refresh settings
with st.sidebar.expander("🔄 Auto-Refresh Settings", expanded=False):
    st.session_state.auto_refresh_enabled = st.checkbox(
        "Enable Auto-refresh",
        value=st.session_state.auto_refresh_enabled,
        help="Automatically refresh the ticket list to show new tickets"
    )
    
    if st.session_state.auto_refresh_enabled:
        # Refresh interval selector
        interval_options = {
            5: "5 seconds",
            10: "10 seconds", 
            30: "30 seconds",
            60: "1 minute"
        }
        st.session_state.refresh_interval_seconds = st.selectbox(
            "Refresh Interval",
            options=list(interval_options.keys()),
            format_func=lambda x: interval_options[x],
            index=list(interval_options.keys()).index(st.session_state.refresh_interval_seconds),
            help="How often to check for new tickets"
        )
        
        # Show last refresh time
        st.caption(f"⏰ Last refresh: {datetime.datetime.now().strftime('%H:%M:%S')}")
        
        # Trigger auto-refresh
        count = st_autorefresh(
            interval=st.session_state.refresh_interval_seconds * 1000,  # Convert to milliseconds
            limit=10000,  # High limit to effectively run indefinitely
            key="ticket_autorefresh",
            debounce=True  # Pause refresh during user interaction
        )
        
        # Show refresh count (optional, for debugging)
        if count > 0:
            st.caption(f"📊 Refresh count: {count}")
    else:
        # Manual refresh button when auto-refresh is disabled
        if st.button("🔄 Refresh Now", use_container_width=True):
            st.rerun()

with st.sidebar.expander("Translation Settings", expanded=False):
    # Language selection for translation
    languages = [
        "English", "Spanish", "French", "German", "Italian", "Portuguese",
        "Chinese (Simplified)", "Chinese (Traditional)", "Japanese", "Korean",
        "Russian", "Arabic", "Hindi", "Dutch", "Polish", "Turkish"
    ]
    if "translation_language" not in st.session_state:
        st.session_state.translation_language = "English"
    
    st.session_state.translation_language = st.selectbox(
        "Translate to:",
        languages,
        index=languages.index(st.session_state.translation_language),
        key="lang_selector"
    )

# Ticket list in sidebar
st.sidebar.markdown("### Tickets")

# Track previously seen tickets for highlighting new ones
if "seen_tickets" not in st.session_state:
    st.session_state.seen_tickets = set()

# Get current ticket IDs
current_ticket_ids = {t[0] for t in tickets}

# Find new tickets (those not previously seen)
new_ticket_ids = current_ticket_ids - st.session_state.seen_tickets

# Display tickets without summaries in sidebar
for t in tickets:
    ticket_id, email, created = t[0], t[1], t[2]
    
    # Simple label without NEW badge or summary
    label = f"#{ticket_id} • {email}"
    
    if st.sidebar.button(label, key=ticket_id):
        st.session_state.tid = ticket_id

# Update seen tickets after display
st.session_state.seen_tickets.update(current_ticket_ids)

if "tid" not in st.session_state:
    st.info("Select a ticket from the sidebar")
    st.stop()

tid = st.session_state.tid
convo = db.conversation(tid)

# Initialize sidebar width in session state if not present
if "sidebar_width" not in st.session_state:
    st.session_state.sidebar_width = 30  # Default 30% for right sidebar

# Create three-column layout: left sidebar is already there, main content, right sidebar
# Calculate column ratios based on sidebar width
main_width = 100 - st.session_state.sidebar_width
main_col, right_col = st.columns([main_width, st.session_state.sidebar_width])

with main_col:
    # Status selector
    current_ticket_status = db.get_status(tid)
    selected_status = st.selectbox(
        "Ticket Status",
        STATUSES,
        index=STATUSES.index(current_ticket_status) if current_ticket_status in STATUSES else 0,
        key=f"status_select_{tid}"
    )
    if selected_status != current_ticket_status:
        db.set_status(tid, selected_status)
        st.success(f"Ticket status set to {selected_status}.")
        st.rerun()

    # Get metadata for sidebar display
    metadata = db.get_ticket_metadata(tid)
    message_count = db.get_message_count(tid)
    
    # Simple header in main area - just the ticket number
    st.header(f"Ticket #{tid}")
    
    # Display summary if available
    summary = db.get_summary(tid)
    if summary:
        # Display summary in user's selected language if it needs translation
        if "translation_language" in st.session_state and st.session_state.translation_language != "English":
            # Check if we have a translated summary in session state
            summary_key = f"summary_trans_{tid}_{st.session_state.translation_language}"
            if summary_key not in st.session_state:
                # Translate the summary (this will happen once per language selection)
                try:
                    translated_summary = llm_client.translate(
                        summary,
                        target_language=st.session_state.translation_language,
                        model=model
                    )
                    st.session_state[summary_key] = translated_summary
                except:
                    st.session_state[summary_key] = summary
            summary_display = st.session_state[summary_key]
        else:
            summary_display = summary
        
        # Display summary in an info box
        st.info(f"📝 **Summary:** {summary_display}")

    # Conversation display with translation (no metadata clutter)
    convo = db.conversation(tid)
    for idx, msg in enumerate(convo):
        role = msg["role"]
        content = msg["content"]
        
        # Enhanced styling with icons
        role_icons = {"customer": "👤", "seller": "🏪", "internal": "📝"}
        role_colors = {"customer": "#e3f2fd", "seller": "#e8f5e9", "internal": "#fff8e1"}
        
        icon = role_icons.get(role, "💬")
        bg_color = role_colors.get(role, "#f5f5f5")
        
        # Enhanced message display with better translate button for customer messages
        safe_content = sanitize_parsed_content(content)
        
        if role == "customer":
            # Use columns for customer messages to include translate button
            col1, col2 = st.columns([10, 1])
            with col1:
                st.markdown(
                    f"""<div class="message-container" style="background:{bg_color};">
                    <div class="message-header">{icon} {role.title()}</div>
                    <div class="message-content">{safe_content}</div>
                    </div>""",
                    unsafe_allow_html=True
                )
            with col2:
                if st.button("🌐", key=f"translate_{tid}_{idx}", 
                           help=f"Translate to {st.session_state.translation_language}"):
                    translation_key = f"translated_{tid}_{idx}"
                    with st.spinner(f"Translating to {st.session_state.translation_language}..."):
                        try:
                            translated = llm_client.translate(
                                content,
                                target_language=st.session_state.translation_language,
                                model=model
                            )
                            st.session_state[translation_key] = translated
                        except Exception as e:
                            st.error(f"Translation failed: {e}")
                            st.session_state[translation_key] = None
        else:
            # Non-customer messages without translate button
            st.markdown(
                f"""<div class="message-container" style="background:{bg_color};">
                <div class="message-header">{icon} {role.title()}</div>
                <div class="message-content">{safe_content}</div>
                </div>""",
                unsafe_allow_html=True
            )
        
        # Display translation if it exists
        translation_key = f"translated_{tid}_{idx}"
        if translation_key in st.session_state and st.session_state[translation_key]:
            st.info(f"**Translation ({st.session_state.translation_language}):** {st.session_state[translation_key]}")

    st.divider()

    # AI Suggest with translation support
    suggest_col1, suggest_col2 = st.columns([2, 1])
    with suggest_col1:
        if st.button("AI: Suggest Response"):
            with st.spinner("Calling LLM…"):
                language = db.get_ticket_language(tid)
                draft = llm_client.draft(db.conversation(tid), model=model, language=language)
                db.set_draft(tid, draft)
                # Clear any existing translation when generating new draft
                if f"translated_draft_{tid}" in st.session_state:
                    del st.session_state[f"translated_draft_{tid}"]

    with suggest_col2:
        if db.get_draft(tid):
            if st.button(f"🌐 Translate Draft", key=f"translate_draft_{tid}", help=f"Translate to {st.session_state.translation_language}"):
                translation_key = f"translated_draft_{tid}"
                with st.spinner(f"Translating draft to {st.session_state.translation_language}..."):
                    try:
                        draft_text = db.get_draft(tid)
                        translated = llm_client.translate(
                            draft_text,
                            target_language=st.session_state.translation_language,
                            model=model
                        )
                        st.session_state[translation_key] = translated
                    except Exception as e:
                        st.error(f"Translation failed: {e}")
                        st.session_state[translation_key] = None

    # Display translated draft if it exists
    translation_key = f"translated_draft_{tid}"
    if translation_key in st.session_state and st.session_state[translation_key]:
        st.success(f"**Draft translated to {st.session_state.translation_language}:**")
        st.info(st.session_state[translation_key])

    # Reply box
    reply_draft = db.get_draft(tid) or ""
    draft = st.text_area("Your Reply", reply_draft, height=150)
    if st.button("Send Reply"):
        to_addr = db.get_reply_address(tid) or ""
        st.info(f"DEBUG: Sending reply to: {to_addr}")  # Debug info for user
        smtp_client.agent_reply(tid, to_addr, draft)
        db.set_status(tid, "in_progress")
        st.success(f"Reply sent to {to_addr} & ticket set to in progress.")
        st.rerun()

    # Internal note
    note = st.text_area("Add Internal Note", height=100)
    if st.button("Add Note"):
        db.add_message(tid, "internal", note)
        db.set_status(tid, "in_progress")
        def generate_and_store_draft(ticket_id):
            try:
                convo = db.conversation(ticket_id)
                language = db.get_ticket_language(ticket_id)
                draft = llm_client.draft(convo, language=language)  # Use ticket's detected language
                db.set_draft(ticket_id, draft)
                logger = get_app_logger()
                logger.info(f"Generated draft for ticket {ticket_id} after note in language {language}")
            except Exception as e:
                logger = get_app_logger()
                logger.error(f"Failed to generate draft for ticket {ticket_id}: {e}")
        
        start_daemon_thread(
            target=generate_and_store_draft,
            args=(tid,),
            name=f"draft-generator-note-{tid}"
        )
        st.success("Note added & ticket set to in progress.")
        st.rerun()

# Right sidebar with ticket details and AI chat
with right_col:
    # Sidebar width control
    with st.expander("⚙️ Adjust Sidebar Width", expanded=False):
        new_width = st.slider(
            "Sidebar Width (%)",
            min_value=20,
            max_value=50,
            value=st.session_state.sidebar_width,
            step=5,
            help="Adjust the width of this sidebar"
        )
        if new_width != st.session_state.sidebar_width:
            st.session_state.sidebar_width = new_width
            st.rerun()
    
    # Comprehensive Ticket Details
    st.markdown("### 📋 Ticket Details")
    
    if metadata:
        # All ticket information in one place
        with st.container():
            # Basic info
            st.markdown(f"**Ticket #:** {tid}")
            st.markdown(f"**Status:** {current_ticket_status}")
            
            # Email details
            if metadata.get("subject"):
                st.markdown(f"**Subject:** {metadata['subject']}")
            if metadata.get("source_addr"):
                st.markdown(f"**From:** {metadata['source_addr']}")
            
            # Order and product info with manual edit capability
            current_order_id = metadata.get("order_id", "")
            
            # Display order ID with edit capability
            if st.button("✏️ Edit Order ID", key=f"edit_order_{tid}"):
                st.session_state[f"editing_order_{tid}"] = True
            
            if st.session_state.get(f"editing_order_{tid}", False):
                col1, col2 = st.columns([3, 1])
                with col1:
                    new_order_id = st.text_input(
                        "Order ID:", 
                        value=current_order_id or "",
                        key=f"order_input_{tid}",
                        placeholder="e.g., 123-4567890-1234567"
                    )
                with col2:
                    if st.button("💾", key=f"save_order_{tid}", help="Save Order ID"):
                        db.update_ticket_metadata(tid, order_id=new_order_id)
                        st.session_state[f"editing_order_{tid}"] = False
                        st.success("Order ID updated!")
                        st.rerun()
            else:
                if current_order_id:
                    st.markdown(f"**Order ID:** {current_order_id}")
                else:
                    st.markdown("**Order ID:** _Not set_")
            
            if metadata.get("product_name"):
                st.markdown(f"**Product:** {metadata['product_name']}")
            if metadata.get("product_asin"):
                st.markdown(f"**ASIN:** {metadata['product_asin']}")
            
            # Timing info
            email_time = metadata.get("email_date") or metadata.get("created_at")
            if email_time:
                st.markdown(f"**Received:** {email_time[:16]}")
            
            # Language info
            if metadata.get("language"):
                lang_display = {"en": "English", "de": "German", "fr": "French", "es": "Spanish", "it": "Italian"}.get(metadata["language"], metadata["language"].upper())
                st.markdown(f"**Language:** {lang_display}")
            
            # Thread info
            st.markdown(f"**Messages:** {message_count}")
            
            # Provider type badge
            provider = metadata.get("provider_type", "email")
            provider_colors = {
                "amazon_marketplace": "#FF9900",
                "email": "#4CAF50",
                "ebay": "#E53238",
                "etsy": "#F1641E",
                "shopify": "#5E8E3E"
            }
            provider_color = provider_colors.get(provider, "#757575")
            provider_display = provider.replace("_", " ").title()
            st.markdown(f"**Platform:** <span style='background-color:{provider_color};color:white;padding:2px 8px;border-radius:4px;font-size:12px;'>{provider_display}</span>", unsafe_allow_html=True)
    
    st.divider()
    
    # Enhanced AI Chat - Always Expanded
    st.markdown("### 💬 AI Assistant")
    
    # Initialize chat state
    chat_key = f"ai_chat_{tid}"
    if chat_key not in st.session_state:
        st.session_state[chat_key] = []
    
    # Direct display without expander for always-visible chat
    st.markdown("**Chat with AI about this ticket:**")
    
    # Larger input area (always visible)
    user_msg = st.text_area(
        "Your message to AI:",
        height=120,
        key=f"ai_input_{tid}",
        placeholder="Type your question or request here..."
    )
    
    col_send, col_clear = st.columns([1, 1])
    with col_send:
        send_button = st.button("📤 Send", key=f"ai_send_{tid}", use_container_width=True)
    with col_clear:
        if st.button("🗑️ Clear Chat", key=f"ai_clear_{tid}", use_container_width=True):
            st.session_state[chat_key] = []
            st.rerun()
    
    # Process message sending
    if send_button and user_msg:
        # Prepare conversation context
        convo_with_context = [
            {"role": msg["role"], "content": msg["content"]}
            for msg in convo
        ]
        convo_with_context.append({"role": "user", "content": user_msg})
        
        # Get AI response
        with st.spinner("AI is thinking..."):
            fallback_model = "groq/deepseek-r1-distill-llama-70b"
            use_model = model or fallback_model
            try:
                # Get ticket language for context-aware responses
                ticket_language = db.get_ticket_language(tid)
                ai_response = llm_client.draft(convo_with_context, model=use_model, language=ticket_language)
            except (ConnectionError, TimeoutError) as e:
                ai_response = f"Connection error: {e}"
            except Exception as e:
                ai_response = f"Error: {e}"
        
        # Store in chat history
        st.session_state[chat_key].append(("You", user_msg))
        st.session_state[chat_key].append(("AI", ai_response))
        st.rerun()
    
    # Display chat history
    if st.session_state[chat_key]:
        st.markdown("#### Chat History")
        chat_container = st.container()
        with chat_container:
            for who, msg in reversed(st.session_state[chat_key][-10:]):  # Show last 10 messages
                if who == "You":
                    st.markdown(f"**🧑 You:**")
                    st.markdown(f"<div style='background:#e3f2fd;padding:8px;border-radius:6px;margin-bottom:8px;'>{msg}</div>", unsafe_allow_html=True)
                else:
                    st.markdown(f"**🤖 AI:**")
                    st.markdown(f"<div style='background:#f0f2f6;padding:8px;border-radius:6px;margin-bottom:8px;'>{msg}</div>", unsafe_allow_html=True)

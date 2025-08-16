# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Email-based ticketing system with AI-powered response drafting. The system automatically monitors an email alias, creates tickets from incoming messages, and provides a Streamlit web interface for managing tickets with AI assistance.

## Key Components

### Architecture
- **Streamlit Frontend** (`app/main.py`): Web interface for ticket management and AI chat
- **Database Layer** (`core/db.py`): SQLite-based ticket and message storage with migration support
- **Email Integration**: 
  - `core/imap_client.py`: Email polling and ticket creation
  - `core/smtp_client.py`: Outbound email handling with auto-acknowledgments
- **AI Integration** (`core/llm_client.py`): OpenAI-compatible LLM client for response drafting
- **Localization** (`core/autoreplies.py`): Multi-language auto-reply support

### Data Model
- **Tickets**: Platform, source address, status (new/in_progress/resolved), draft responses, reply addresses
- **Messages**: Ticket conversations with roles (customer/seller/internal)
- **Status Flow**: new → in_progress → resolved

## Development Commands

### Environment Setup
```bash
# Install dependencies
pip install -r requirements.txt

# Required environment variables in .env:
IMAP_USER=your_email@domain.com
IMAP_PASS=your_app_password
SMTP_USER=your_email@domain.com
SMTP_PASS=your_app_password
LITELLM_API_KEY=your_llm_api_key  # or OPENAI_API_KEY
```

### Running the Application
```bash
# Start web interface
streamlit run app/main.py

# Start email poller (separate terminal)
python -m core.imap_client

# Database initialization (automatic on first run)
python -c "from core.db import init_db, migrate_db; init_db(); migrate_db()"
```

### Configuration
Main config in `config.yaml`:
- Email server settings (IMAP/SMTP hosts and ports)
- Monitored email alias (`alias_to_fetch`)
- LLM endpoint and default model
- Database path and polling interval

## Key Patterns

### Database Operations
- All DB functions use context managers for connection management
- Schema migrations handled in `migrate_db()` with graceful column additions
- Conversation data returned as list of `{"role": str, "content": str}` dicts

### Email Processing
- Automatic language detection from email addresses (e.g., `customerservice+en@domain.com`)
- Auto-reply messages sent immediately upon ticket creation
- Reply-to address hierarchy: reply_to → to_addr → source_addr

### AI Integration
- Draft responses generated asynchronously using threading
- Model selection available in UI with fallback to configured default
- System prompts distinguish between customer-visible and internal messages
- Chat interface for AI assistance with specific tickets

### Threading Usage
- Draft generation runs in daemon threads to avoid blocking UI
- Used in email polling, internal note processing, and reply sending

## Testing
No formal test framework configured. Manual testing via:

### Core Functionality
- Send test emails to configured alias
- Verify ticket creation and status updates in web interface
- Test AI response generation with different models
- Validate multi-language auto-reply functionality

### OpenRouter Integration Testing
1. **Provider Switching**:
   - Open the Streamlit app (`streamlit run app/main.py`)
   - Verify you can switch between "litellm" and "openrouter" providers using the radio buttons
   - Confirm the UI displays the correct configured model for each provider:
     - LiteLLM should show "gpt-4o-mini"
     - OpenRouter should show "z-ai/glm-4.5-air:free"

2. **Model Configuration Verification**:
   - Check that `config.yaml` contains the correct provider configurations:
     - LiteLLM endpoint: `http://maris:4000/v1/`
     - OpenRouter endpoint: `https://openrouter.ai/api/v1`
     - Correct models for each provider

3. **Environment Variables**:
   - Ensure `.env` file contains both `LITELLM_API_KEY` (or `OPENAI_API_KEY`) and `OPENROUTER_API_KEY`
   - Verify API keys are properly loaded when switching providers

4. **AI Response Generation**:
   - Test AI response generation with both providers
   - Verify responses are generated without making unnecessary API calls to fetch model lists
   - Confirm the application uses the model directly from config.yaml

5. **Error Handling**:
   - Test behavior when switching to a provider with invalid configuration
   - Verify proper error messages are displayed in the Streamlit UI
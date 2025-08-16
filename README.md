# AI-Powered Email Ticketing System

An intelligent email-based ticketing system with AI-powered response drafting. Automatically monitors email inboxes, creates tickets from incoming messages, and provides a web interface for managing customer support with AI assistance.

## Features

- **Automatic Email Monitoring**: Continuously polls configured email accounts for new messages
- **Smart Ticket Creation**: Automatically creates tickets from incoming emails with intelligent parsing
- **AI-Powered Responses**: Generate draft responses using OpenAI-compatible LLMs
- **Multi-Language Support**: Auto-replies in multiple languages based on email address detection
- **Web Interface**: Clean Streamlit-based UI for ticket management
- **Real-time Updates**: Live ticket status tracking and conversation threading
- **Flexible LLM Integration**: Support for LiteLLM, OpenRouter, or any OpenAI-compatible endpoint

## Quick Start

### Prerequisites

- Python 3.8+
- Email account with IMAP/SMTP access
- OpenAI API key or compatible LLM endpoint

### Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/ticketing-app.git
cd ticketing-app
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Configure environment variables:
```bash
cp .env.example .env
# Edit .env with your credentials
```

4. Configure the application:
```bash
cp config.example.yaml config.yaml
# Edit config.yaml with your settings
```

5. Run the application:
```bash
# Start the web interface (database will be created automatically)
streamlit run app/main.py

# In a separate terminal, start the email poller
python -m core.imap_client
```

## Configuration

### Environment Variables (.env)

```env
# Email credentials
IMAP_USER=your_email@example.com
IMAP_PASS=your_app_password
SMTP_USER=your_email@example.com
SMTP_PASS=your_app_password

# LLM API keys (choose one)
LITELLM_API_KEY=your_api_key
# or
OPENROUTER_API_KEY=your_api_key
```

### Application Settings (config.yaml)

```yaml
# Email server configuration
email:
  imap_host: imap.gmail.com
  imap_port: 993
  smtp_host: smtp.gmail.com
  smtp_port: 465

# Monitored email alias
alias_to_fetch: support@example.com

# LLM provider configuration
llm:
  provider: litellm  # or 'openrouter'
  litellm:
    endpoint: http://localhost:4000/v1/
    model: gpt-4o-mini
```

## Architecture

```
ticketing-app/
├── app/                  # Streamlit web interface
│   └── main.py          # Main application UI
├── core/                # Core business logic
│   ├── db.py           # Database operations
│   ├── imap_client.py  # Email polling
│   ├── smtp_client.py  # Email sending
│   ├── llm_client.py   # AI integration
│   ├── email_parser.py # Email parsing logic
│   └── ...             # Supporting modules
├── data/               # SQLite database (auto-created)
└── config.yaml         # Application configuration
```

## Features in Detail

### Ticket Management
- Automatic ticket creation from emails
- Status tracking (new → in_progress → resolved)
- Conversation threading
- Internal notes support

### AI Integration
- Multiple LLM provider support
- Context-aware response generation
- Model selection in UI
- Asynchronous draft generation

### Email Processing
- Smart email parsing for various formats
- Platform detection (Amazon, eBay, etc.)
- Auto-acknowledgment emails
- Multi-language support

## Development

### Running Tests
```bash
pytest tests/
```

### Database Schema
The system uses SQLite with automatic initialization and migrations. Schema includes:
- `tickets`: Main ticket records
- `messages`: Conversation messages
- Database automatically created on first run
- Automatic schema updates on startup

## Contributing

We welcome contributions! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for details.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## Security

- Never commit `.env` files or API keys
- Use app-specific passwords for email accounts
- Store sensitive configuration in environment variables
- Regular security updates for dependencies

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Support

- **Issues**: [GitHub Issues](https://github.com/yourusername/ticketing-app/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/ticketing-app/discussions)
- **Documentation**: [Wiki](https://github.com/yourusername/ticketing-app/wiki)

## Acknowledgments

- Built with [Streamlit](https://streamlit.io/)
- AI powered by [OpenAI](https://openai.com/) compatible APIs
- Email handling via [imap-tools](https://github.com/ikvk/imap_tools)

---

Made with ❤️ for customer support teams everywhere
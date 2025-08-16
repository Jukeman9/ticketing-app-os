# Contributing to AI-Powered Email Ticketing System

First off, thank you for considering contributing to this project! 🎉

## Code of Conduct

This project and everyone participating in it is governed by our Code of Conduct. By participating, you are expected to uphold this code.

## How Can I Contribute?

### Reporting Bugs

Before creating bug reports, please check existing issues to avoid duplicates. When you create a bug report, include as many details as possible:

- **Use a clear and descriptive title**
- **Describe the exact steps to reproduce the problem**
- **Provide specific examples**
- **Describe the behavior you observed and what you expected**
- **Include screenshots if relevant**
- **Include your configuration** (without sensitive data)

### Suggesting Enhancements

Enhancement suggestions are tracked as GitHub issues. When creating an enhancement suggestion:

- **Use a clear and descriptive title**
- **Provide a detailed description of the suggested enhancement**
- **Provide specific examples to demonstrate the steps**
- **Describe the current behavior and expected behavior**
- **Explain why this enhancement would be useful**

### Pull Requests

1. Fork the repo and create your branch from `main`
2. If you've added code that should be tested, add tests
3. Ensure the test suite passes
4. Make sure your code follows the existing style
5. Issue that pull request!

## Development Process

### Setting Up Your Development Environment

1. Fork and clone the repository
2. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
3. Install development dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy and configure environment files:
   ```bash
   cp .env.example .env
   cp config.example.yaml config.yaml
   ```

### Code Style

- Follow PEP 8 for Python code
- Use meaningful variable and function names
- Add docstrings to all functions and classes
- Keep functions focused and small
- Add type hints where appropriate

### Testing

- Write tests for new features
- Ensure all tests pass before submitting PR
- Aim for good test coverage
- Test edge cases

### Commit Messages

- Use the present tense ("Add feature" not "Added feature")
- Use the imperative mood ("Move cursor to..." not "Moves cursor to...")
- Limit the first line to 72 characters or less
- Reference issues and pull requests liberally after the first line

Example:
```
Add AI model selection feature

- Implement model dropdown in UI
- Add support for multiple LLM providers
- Update configuration schema

Fixes #123
```

## Project Structure

```
core/               # Core business logic
  ├── db.py        # Database operations
  ├── imap_client.py # Email polling
  ├── smtp_client.py # Email sending
  └── llm_client.py  # AI integration

app/               # Web interface
  └── main.py      # Streamlit application

tests/             # Test suite
  └── ...
```

## Documentation

- Update README.md if you change functionality
- Add docstrings to new functions/classes
- Update configuration examples if needed
- Document any new environment variables

## Questions?

Feel free to open an issue with your question or reach out through GitHub Discussions.

Thank you for contributing! 🚀
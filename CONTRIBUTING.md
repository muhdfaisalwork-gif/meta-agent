# Contributing to Social Nexus Agent

Thank you for contributing to **Social Nexus Agent**!

## Development Setup
1. Fork and clone the repository.
2. Ensure `ffmpeg` is installed on your PATH.
3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   playwright install chromium
   ```
4. Run the automated test suite:
   ```bash
   python -m pytest -v
   ```

## Guidelines
- Never commit `chrome_profile/` session cookies or `.env` API tokens.
- Adhere to the **82-Rule Humanizer** and `ProgentPolicyGate` checks for all publish & reply paths.
- Include unit tests in `tests/` for new connectors or features.

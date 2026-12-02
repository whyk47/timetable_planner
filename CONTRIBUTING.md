# Contributing

Thanks for helping. Keep changes small and tested.

1. Fork the repo and create a branch.
2. Install: `pip install -e ".[dev]"` (Python 3.12 or newer).
3. Run `ruff check .`, `ruff format .` and `pytest` before you push. Tests must run with no
   network, browser or display.
4. Never commit credentials, `.env`, or real STARS downloads. Sanitise any new sample page: remove
   your name, matric number, session cookies and tokens.
5. Open a pull request that explains the change and why.

Report bugs as issues. If STARS changed its layout, attach a sanitised sample page.

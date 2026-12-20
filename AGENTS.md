# Instructions for the coding agent

- Read PLAN.md before any task and follow it. Ask before changing the plan.
- Language: Python 3.12. UI: Streamlit. Data models: Pydantic.
- Never put API keys in code. Read them from environment variables (.env, see .env.example).
- Write a unit test in tests/ for every validation rule and helper function.
- Keep functions small and add short docstrings.
- Do not add a library without explaining why.
- After each change, run the tests (pytest) and report the result.
- VAT in Kazakhstan: 16% from 1 Jan 2026, 12% before. Do not hardcode a single rate.
- Run Python and pytest from the project virtual environment if it exists: .venv\Scripts\python.exe on Windows, .venv/bin/python on Mac/Linux. In GitHub Codespaces use plain python and pytest.
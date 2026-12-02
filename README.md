# AI Test Case Generator

A tool for manual QA testers. Paste a requirement or user story and it writes structured test cases (ID, title, type, priority, preconditions, steps, expected result). You can download them as a CSV file for Excel, or copy them straight into Jira or TestRail.

## Features
- **Two modes**
  - **AI mode**: sends the requirement to the Claude API and returns 10–20 test cases in a fixed JSON format.
  - **Offline rules mode**: no API key needed. It finds the fields (email, password, phone, OTP, date, amount, file…) and actions (login, sign up, search, upload, checkout…) in the requirement. Then it applies standard QA techniques: equivalence partitioning, boundary value analysis, negative testing, security checks (SQL injection, XSS, account lock, OTP expiry) and usability checks (mobile, keyboard, refresh/back).
- **Export:** CSV (opens in Excel) or copy as a table.
- **REST API** built with FastAPI (`POST /api/generate`, `POST /api/generate.csv`).
- **Command-line tool** for quick use or scripts.
- **Unit tests** with pytest.

## Tech stack
Python · FastAPI · Anthropic Claude API · HTML/CSS/JavaScript · pytest

## Run it
```bash
pip install -r requirements.txt

# web app
uvicorn app:app --reload          # open http://127.0.0.1:8000

# optional: AI mode
export ANTHROPIC_API_KEY=your_key  # Windows: set ANTHROPIC_API_KEY=your_key

# command line
python cli.py "As a user I want to log in with email and password" --csv test_cases.csv

# tests
pytest -q
```

`static/index.html` also works on its own: open it in a browser and it uses the offline rules engine.

## Project structure
```
generator.py       core logic: rules engine, Claude AI engine, CSV/Markdown export
app.py             FastAPI web app and REST API
cli.py             command-line interface
static/index.html  web page (works with the API or standalone)
test_generator.py  unit and API tests
```

## Example output (login requirement)
| ID | Title | Type | Priority |
|---|---|---|---|
| TC-001 | Login with all valid data | Positive | High |
| TC-002 | Email left empty | Negative | High |
| TC-004 | Email boundary values | Boundary | Medium |
| TC-011 | Login with wrong password | Negative | High |
| TC-013 | Account lock after repeated failed logins | Security | Medium |
| TC-018 | Works on mobile screen size | Usability | Medium |

## Author
Muhammad Touseef, BS Computer Science (UMT), MS Data Science (Minhaj University Lahore)

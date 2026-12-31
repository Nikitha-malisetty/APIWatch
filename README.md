# APIWatch

Developers often learn their website is down only when users complain.
APIWatch checks URLs regularly, records the results and alerts the owner.

## Features (scope)
- Sign up and log in
- Add and delete up to 10 URLs
- Automatic checks, plus "check now"
- Status, response time, uptime % and recent failures
- Alert after 3 failures in a row, and again on recovery
- Private addresses blocked
- Simple dashboard

Out of scope: teams, password reset, email verification, charts.

## Structure
    app/main.py       API endpoints and scheduler
    app/database.py   tables
    app/auth.py       login and password hashing
    app/checker.py    URL checks and alert rules
    app/alerts.py     email
    static/index.html dashboard
    tests/            automated tests

## Run (Windows Command Prompt)
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    fastapi dev app/main.py

Dashboard: http://127.0.0.1:8000
API docs: http://127.0.0.1:8000/docs (sign up with POST /signup, then click Authorize)

## Test
    python -m pytest

## The 7 phases
| Phase | What | Where to look |
|---|---|---|
| 1 | Add, list, delete, check | main.py, checker.ping |
| 2 | Automatic checks | main.lifespan, checker.check_all |
| 3 | History and uptime | main.get_monitors, main.history |
| 4 | Alerts | checker.check_monitor, alerts.py |
| 5 | Login and blocking private addresses | auth.py, checker.is_safe_url |
| 6 | Tests, PostgreSQL, dashboard | tests/, database.py, static/ |
| 7 | Deploy | below |

## Settings
Copy `.env.example` to `.env`.

**PostgreSQL:** install it, create a database named `apiwatch`, then set `DATABASE_URL`.

**Email:** set the SMTP values. Gmail needs an "app password", not your normal password.

## Deploy (Render)
1. Push this folder to GitHub.
2. In Render, create a PostgreSQL database and a Web Service from the repository.
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Environment variables: `DATABASE_URL` (the database's internal URL) and `PYTHON_VERSION=3.11.9`

Free plan limits (check Render's current docs):
- The service sleeps after 15 minutes without visitors, so checks stop.
- The free database expires after 30 days.
- SMTP email is blocked, so alerts only appear in the logs.

## Known limitations
- Checks run one after another, so it suits a small number of URLs.
- Run only one server process, or each one repeats the checks.
- Redirects are not followed; a redirect counts as up.
- A site could change its DNS between the safety check and the request.
- Sign-up doesn't verify email, so don't open it to the public with email enabled.
- No limit on login attempts.

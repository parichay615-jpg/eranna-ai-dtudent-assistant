# Eranna AI Student Assistant — Version 2

## What's new in V2?
- User registration and login with securely hashed passwords.
- SQLite database for accounts, tasks, notes, chat history and quiz scores.
- Personal dashboard with study statistics.
- AI tutor with Learn, Exam Answer and Revision modes.
- Persistent study planner and notes.
- Quiz practice with saved results.
- Responsive phone and laptop layout.

## Run on Windows 11 (VS Code)
1. Extract this ZIP and open the folder in VS Code.
2. Open Terminal → New Terminal.
3. Run these commands one at a time:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
copy .env.example .env
py app.py
```

If PowerShell blocks activation, skip activation and run:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

4. Open `http://127.0.0.1:5000`.
5. Create an account and sign in. The SQLite database is created automatically.

## Enable actual AI answers
1. Obtain an API key from your AI provider account.
2. Open `.env` and set `OPENAI_API_KEY=your_key_here`.
3. Save `.env` and restart `py app.py`.
4. Keep `.env` private. Do not upload it to GitHub or share your key. API usage may cost money and requires provider access/billing.

Without a key, the tutor operates in demo mode and clearly tells you it is not generating AI subject answers. Planner, notes, accounts and quiz still work.

## Important
- This is a learning/demo project. Before public deployment, set a strong random `FLASK_SECRET_KEY`, turn off Flask debug mode, use HTTPS and a production WSGI server, add CSRF protection, rate limits, backups and privacy disclosures.
- Passwords are hashed. This starter does not include email verification or password reset.
- Study data is stored in the local SQLite database file `eranna_v2.db`.

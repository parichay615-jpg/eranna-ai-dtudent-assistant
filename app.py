import os, sqlite3
from datetime import datetime, date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "replace-this-development-secret")
DB = os.path.join(os.path.dirname(__file__), "eranna_v2.db")

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, title TEXT NOT NULL,
            due_date TEXT, done INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS notes(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, title TEXT NOT NULL,
            body TEXT NOT NULL, updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS chat_history(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, role TEXT NOT NULL,
            message TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS quiz_results(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, topic TEXT NOT NULL,
            score INTEGER NOT NULL, total INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """)

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def ai_answer(message, mode):
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        return ("Eranna AI is in demo mode because no API key is configured. "
                "Your question was received: " + message + "\n\n"
                "To activate AI answers, add your API key to the private .env file "
                "and restart the app. You can still use the planner, notes, quiz and dashboard.")
    try:
        from openai import OpenAI
        client = OpenAI(api_key=key)
        response = client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            instructions=("You are Eranna AI, a patient tutor for school and college students. "
                          "Explain clearly in simple language, step by step, with examples. "
                          "For exam mode, format as an exam-ready answer and include key points. "
                          "For quiz mode, create questions only when asked. Do not invent facts. "
                          "Encourage understanding and independent work. Current mode: " + mode),
            input=message,
            max_output_tokens=1100
        )
        return response.output_text
    except Exception:
        app.logger.exception("AI provider request failed")
        return "I could not connect to the AI service. Check the API key, internet, model access and billing settings. Your saved study data is safe."

@app.route("/")
def home():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return render_template("landing.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 6:
            flash("Enter your name, a valid email and a password with at least 6 characters.", "error")
            return render_template("auth.html", mode="register")
        try:
            with db() as con:
                con.execute("INSERT INTO users(name,email,password,created_at) VALUES(?,?,?,?)",
                            (name, email, generate_password_hash(password), datetime.now().isoformat(timespec="seconds")))
            flash("Account created. Please sign in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("That email is already registered.", "error")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    uid = session["user_id"]
    with db() as con:
        tasks = con.execute("SELECT * FROM tasks WHERE user_id=? ORDER BY done,due_date IS NULL,due_date,id DESC LIMIT 8", (uid,)).fetchall()
        notes = con.execute("SELECT * FROM notes WHERE user_id=? ORDER BY updated_at DESC LIMIT 5", (uid,)).fetchall()
        stats = {
            "tasks": con.execute("SELECT COUNT(*) FROM tasks WHERE user_id=?", (uid,)).fetchone()[0],
            "done": con.execute("SELECT COUNT(*) FROM tasks WHERE user_id=? AND done=1", (uid,)).fetchone()[0],
            "notes": con.execute("SELECT COUNT(*) FROM notes WHERE user_id=?", (uid,)).fetchone()[0],
            "quizzes": con.execute("SELECT COUNT(*) FROM quiz_results WHERE user_id=?", (uid,)).fetchone()[0]
        }
    return render_template("dashboard.html", tasks=tasks, notes=notes, stats=stats)

@app.route("/tutor")
@login_required
def tutor():
    with db() as con:
        history = con.execute("SELECT role,message FROM chat_history WHERE user_id=? ORDER BY id DESC LIMIT 30", (session["user_id"],)).fetchall()
    return render_template("tutor.html", history=list(reversed(history)))

@app.post("/api/chat")
@login_required
def chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    mode = str(data.get("mode", "learn"))[:30]
    if not message:
        return jsonify({"error": "Type a question first."}), 400
    answer = ai_answer(message, mode)
    now = datetime.now().isoformat(timespec="seconds")
    with db() as con:
        con.execute("INSERT INTO chat_history(user_id,role,message,created_at) VALUES(?,?,?,?)",
                    (session["user_id"], "user", message, now))
        con.execute("INSERT INTO chat_history(user_id,role,message,created_at) VALUES(?,?,?,?)",
                    (session["user_id"], "assistant", answer, now))
    return jsonify({"reply": answer})

@app.route("/planner", methods=["GET", "POST"])
@login_required
def planner():
    uid = session["user_id"]
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        due = request.form.get("due_date", "")
        if title:
            with db() as con:
                con.execute("INSERT INTO tasks(user_id,title,due_date,created_at) VALUES(?,?,?,?)",
                            (uid, title, due or None, datetime.now().isoformat(timespec="seconds")))
        return redirect(url_for("planner"))
    with db() as con:
        tasks = con.execute("SELECT * FROM tasks WHERE user_id=? ORDER BY done,due_date IS NULL,due_date,id DESC", (uid,)).fetchall()
    return render_template("planner.html", tasks=tasks)

@app.post("/task/<int:task_id>/toggle")
@login_required
def toggle_task(task_id):
    with db() as con:
        con.execute("UPDATE tasks SET done=CASE done WHEN 0 THEN 1 ELSE 0 END WHERE id=? AND user_id=?",
                    (task_id, session["user_id"]))
    return redirect(url_for("planner"))

@app.post("/task/<int:task_id>/delete")
@login_required
def delete_task(task_id):
    with db() as con:
        con.execute("DELETE FROM tasks WHERE id=? AND user_id=?", (task_id, session["user_id"]))
    return redirect(url_for("planner"))

@app.route("/notes", methods=["GET", "POST"])
@login_required
def notes():
    uid = session["user_id"]
    if request.method == "POST":
        title = request.form.get("title", "").strip() or "Untitled note"
        body = request.form.get("body", "").strip()
        if body:
            with db() as con:
                con.execute("INSERT INTO notes(user_id,title,body,updated_at) VALUES(?,?,?,?)",
                            (uid, title, body, datetime.now().isoformat(timespec="seconds")))
        return redirect(url_for("notes"))
    with db() as con:
        rows = con.execute("SELECT * FROM notes WHERE user_id=? ORDER BY updated_at DESC", (uid,)).fetchall()
    return render_template("notes.html", notes=rows)

@app.post("/note/<int:note_id>/delete")
@login_required
def delete_note(note_id):
    with db() as con:
        con.execute("DELETE FROM notes WHERE id=? AND user_id=?", (note_id, session["user_id"]))
    return redirect(url_for("notes"))

@app.route("/quiz", methods=["GET", "POST"])
@login_required
def quiz():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        topic = str(data.get("topic", "General")).strip()[:80]
        score, total = int(data.get("score", 0)), int(data.get("total", 0))
        if total > 0 and 0 <= score <= total:
            with db() as con:
                con.execute("INSERT INTO quiz_results(user_id,topic,score,total,created_at) VALUES(?,?,?,?,?)",
                            (session["user_id"], topic, score, total, datetime.now().isoformat(timespec="seconds")))
        return jsonify({"saved": True})
    with db() as con:
        results = con.execute("SELECT * FROM quiz_results WHERE user_id=? ORDER BY id DESC LIMIT 10", (session["user_id"],)).fetchall()
    return render_template("quiz.html", results=results)

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

init_db()
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=True)

from flask import Flask, request, redirect, session, render_template_string
import sqlite3
from datetime import datetime, timedelta
import os
from werkzeug.security import generate_password_hash, check_password_hash
from spellchecker import SpellChecker

app = Flask(__name__)
app.secret_key = "supersecret"

spell = SpellChecker()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "tasks.db")

def get_db():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        master TEXT,
        fav_color TEXT,
        fav_fruit TEXT
    )
    """)
    c.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        name TEXT,
        status TEXT,
        priority TEXT,
        due_date TEXT,
        day TEXT
    )
    """)
    conn.commit()
    conn.close()

init_db()

def correct_word(word):
    if len(word) <= 2:
        return word
    corrected = spell.correction(word)
    return corrected if corrected else word

STYLE = """
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<body style="background:#e6f0ff;">
<div class="container mt-5">
"""
END = "</div></body>"

# ---------------- HOME ----------------
@app.route("/")
def home():
    return render_template_string(STYLE + """
    <div class="text-center">
        <h1>🚀 Smart Task Manager</h1>
        <a href="/login" class="btn btn-primary">Start</a>
    </div>
    """ + END)

# ---------------- SIGNUP ----------------
@app.route("/signup", methods=["GET","POST"])
def signup():
    message = ""
    if request.method=="POST":
        u = request.form["username"]
        p = generate_password_hash(request.form["password"])
        m = request.form["master"]
        c1 = request.form["fav_color"].lower()
        f1 = request.form["fav_fruit"].lower()
        conn = get_db()
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users VALUES(NULL,?,?,?,?,?)",(u,p,m,c1,f1))
            conn.commit()
            return redirect("/login")
        except:
            message = "❌ Username already exists"
    return render_template_string(STYLE + f"""
    <h2>Signup</h2>
    <p style="color:red;">{message}</p>
    <form method="POST">
        <input name="username" class="form-control" placeholder="Username" required><br>
        <input type="password" name="password" class="form-control" placeholder="Password" required><br>
        <input name="master" class="form-control" placeholder="Master Key" required><br>
        <input name="fav_color" class="form-control" placeholder="Favorite Color" required><br>
        <input name="fav_fruit" class="form-control" placeholder="Favorite Fruit" required><br>
        <button class="btn btn-success">Signup</button>
    </form>
    """ + END)

# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET","POST"])
def login():
    message = ""
    lock_time_remaining = None
    if "wrong_attempts" not in session:
        session["wrong_attempts"] = 0
    if "lock_time" in session:
        if datetime.now() < session["lock_time"]:
            lock_time_remaining = (session["lock_time"] - datetime.now()).seconds
        else:
            session.pop("lock_time", None)
            session["wrong_attempts"] = 0
    if request.method=="POST":
        if lock_time_remaining:
            message = f"❌ Too many wrong attempts! Try again in {lock_time_remaining} seconds."
        else:
            u = request.form["username"]
            p = request.form["password"]
            conn = get_db()
            c = conn.cursor()
            c.execute("SELECT id,password FROM users WHERE username=?",(u,))
            user = c.fetchone()
            if user and check_password_hash(user[1],p):
                session["user_id"] = user[0]
                session["wrong_attempts"] = 0
                return redirect("/dashboard")
            else:
                session["wrong_attempts"] += 1
                if session["wrong_attempts"] >= 3:
                    session["lock_time"] = datetime.now() + timedelta(minutes=2)
                    message = "❌ Too many wrong attempts! Account locked for 2 minutes."
                else:
                    message = f"❌ Invalid login. Attempt {session['wrong_attempts']}/3"
    return render_template_string(STYLE + f"""
    <h2>Login</h2>
    <p style="color:red;">{message}</p>
    <form method="POST">
        <input name="username" class="form-control" placeholder="Username" required><br>
        <input type="password" name="password" class="form-control" placeholder="Password" required><br>
        <div class="d-flex justify-content-between">
            <button class="btn btn-primary">Login</button>
            <a href="/forgot" class="btn btn-warning">Forgot Password?</a>
            <a href="/signup" class="btn btn-success">Create Account</a>
        </div>
    </form>
    """ + END)

# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect("/login")
    return render_template_string(STYLE + """
    <h2>Dashboard</h2>
    <a href="/add" class="btn btn-success">Add Task</a>
    <a href="/view" class="btn btn-info">View Tasks</a>
    <a href="/search" class="btn btn-primary">Search Task</a>
    <a href="/logout" class="btn btn-danger">Logout</a>
    """ + END)

# ---------------- ADD TASK ----------------
@app.route("/add", methods=["GET","POST"])
def add():
    if "user_id" not in session:
        return redirect("/login")
    message = ""
    if request.method=="POST":
        tasks_input = request.form["tasks"]
        date = request.form.get("date") or datetime.today().strftime("%Y-%m-%d")
        priority = request.form["priority"]
        conn = get_db()
        c = conn.cursor()
        tasks = [t.strip() for t in tasks_input.split(",") if t.strip()]
        day = datetime.strptime(date,"%Y-%m-%d").strftime("%A")
        for t in tasks:
            t_corrected = " ".join([correct_word(w) for w in t.split()])
            c.execute("SELECT id FROM tasks WHERE user_id=? AND name=? AND due_date=?",
                      (session["user_id"], t_corrected, date))
            if c.fetchone():
                message = f"❌ Task '{t_corrected}' already exists on {date}!"
                break
            c.execute("INSERT INTO tasks (user_id,name,status,priority,due_date,day) VALUES(?,?,?,?,?,?)",
                      (session["user_id"], t_corrected, "Pending", priority, date, day))
        conn.commit()
        if not message:
            return redirect("/view")
    today = datetime.today().strftime("%Y-%m-%d")
    return render_template_string(STYLE + f"""
    <h2>Add Task</h2>
    <p style="color:red;">{message}</p>
    <form method="POST">
        <input type="date" name="date" value="{today}" class="form-control"><br>
        <input name="tasks" class="form-control" placeholder="Task1, Task2, Task3" required><br>
        <select name="priority" class="form-control">
            <option>High</option><option>Medium</option><option>Low</option>
        </select><br>
        <button class="btn btn-success">Add</button>
    </form>
    """ + END)

# ---------------- VIEW TASKS ----------------
@app.route("/view")
def view():
    if "user_id" not in session:
        return redirect("/login")
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM tasks WHERE user_id=? ORDER BY due_date ASC",(session["user_id"],))
    data = c.fetchall()
    html = STYLE + """
    <style>
    .date-card { background: #fff; border-radius: 10px; padding: 15px; margin-bottom: 20px; border-left:6px solid #2563eb; }
    .task-box { padding:10px; border-bottom:1px solid #eee; margin-bottom:5px; }
    .completed { background-color:#d1e7dd; border-radius:6px; }
    </style>
    <h2>Tasks</h2>
    """
    grouped = {}
    for t in data:
        grouped.setdefault(t[5],[]).append(t)
    for date, tasks in grouped.items():
        day = tasks[0][6]
        nice_date = datetime.strptime(date,"%Y-%m-%d").strftime("%d-%m-%Y")
        html += f"<div class='date-card'><h5>📅 {nice_date} ({day})</h5>"
        for t in tasks:
            cls = "task-box completed" if t[3]=="Completed" else "task-box"
            html += f"<div class='{cls}'>📝 {t[2]}<br>⚡ {t[4]} | 📌 {t[3]}<br>"
            html += f"<a href='/toggle/{t[0]}' class='btn btn-warning btn-sm'>Toggle</a> "
            html += f"<a href='/edit/{t[0]}' class='btn btn-primary btn-sm'>Edit</a> "
            html += f"<a href='/delete/{t[0]}' class='btn btn-danger btn-sm'>Delete</a></div>"
        html += "</div>"
    return html + END

# ---------------- TOGGLE TASK STATUS ----------------
@app.route("/toggle/<int:id>")
def toggle(id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT status FROM tasks WHERE id=?",(id,))
    s = c.fetchone()[0]
    new = "Completed" if s=="Pending" else "Pending"
    c.execute("UPDATE tasks SET status=? WHERE id=?",(new,id))
    conn.commit()
    return redirect("/view")

# ---------------- EDIT TASK ----------------
@app.route("/edit/<int:id>", methods=["GET","POST"])
def edit(id):
    if "user_id" not in session:
        return redirect("/login")
    conn = get_db()
    c = conn.cursor()
    if request.method=="POST":
        name = request.form["name"]
        priority = request.form["priority"]
        date = request.form["date"]
        day = datetime.strptime(date,"%Y-%m-%d").strftime("%A")
        c.execute("UPDATE tasks SET name=?,priority=?,due_date=?,day=? WHERE id=? AND user_id=?",
                  (name,priority,date,day,id,session["user_id"]))
        conn.commit()
        return redirect("/view")
    c.execute("SELECT name,priority,due_date FROM tasks WHERE id=? AND user_id=?",
              (id,session["user_id"]))
    task = c.fetchone()
    return render_template_string(STYLE + f"""
    <h2>Edit Task</h2>
    <form method="POST">
        <input name="name" class="form-control" value="{task[0]}"><br>
        <input type="date" name="date" class="form-control" value="{task[2]}"><br>
        <select name="priority" class="form-control">
            <option {"selected" if task[1]=="High" else ""}>High</option>
            <option {"selected" if task[1]=="Medium" else ""}>Medium</option>
            <option {"selected" if task[1]=="Low" else ""}>Low</option>
        </select><br>
        <button class="btn btn-success">Update</button>
    </form>
    """ + END)

# ---------------- DELETE TASK ----------------
@app.route("/delete/<int:id>")
def delete(id):
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM tasks WHERE id=?",(id,))
    conn.commit()
    return redirect("/view")

# ---------------- SEARCH TASKS ----------------
@app.route("/search", methods=["GET","POST"])
def search():
    if "user_id" not in session:
        return redirect("/login")
    results = []
    if request.method=="POST":
        search_text = request.form.get("search","").strip()
        status = request.form.get("status","")
        priority = request.form.get("priority","")
        date = request.form.get("date","")
        conn = get_db()
        c = conn.cursor()
        query = "SELECT * FROM tasks WHERE user_id=?"
        params = [session["user_id"]]
        if search_text:
            query += " AND name LIKE ?"
            params.append(f"%{search_text}%")
        if status:
            query += " AND status=?"
            params.append(status)
        if priority:
            query += " AND priority=?"
            params.append(priority)
        if date:
            query += " AND due_date=?"
            params.append(date)
        c.execute(query, params)
        results = c.fetchall()
    html = STYLE + """
    <h2>🔍 Search Tasks</h2>
    <form method="POST">
        <input name="search" class="form-control" placeholder="Search"><br>
        <select name="status" class="form-control">
            <option value="">All</option><option>Pending</option><option>Completed</option>
        </select><br>
        <select name="priority" class="form-control">
            <option value="">All</option><option>High</option><option>Medium</option><option>Low</option>
        </select><br>
        <input type="date" name="date" class="form-control"><br>
        <button class="btn btn-primary">Search</button>
        <a href="/dashboard" class="btn btn-secondary">Dashboard</a>
    </form><br>
    """
    for t in results:
        html += f"{t[2]} - {t[3]} - {t[4]} - {t[5]}<br>"
    return html + END

# ---------------- FORGOT PASSWORD ----------------
@app.route("/forgot", methods=["GET","POST"])
def forgot():
    if request.method=="POST":
        username = request.form.get("username","").strip()
        master = request.form.get("master","").strip()
        color = request.form.get("fav_color","").lower()
        fruit = request.form.get("fav_fruit","").lower()
        conn = get_db()
        c = conn.cursor()
        if username and master:
            c.execute("SELECT id FROM users WHERE username=? AND master=?",(username,master))
            user = c.fetchone()
            if user:
                session["reset_user"] = user[0]
                return redirect("/reset")
            else:
                return "❌ Invalid username or master key"
        if color and fruit:
            c.execute("SELECT id FROM users WHERE fav_color=? AND fav_fruit=?",(color,fruit))
            user = c.fetchone()
            if user:
                session["reset_user_sec"] = user[0]
                return redirect("/reset_sec")
            else:
                return "❌ Incorrect favorite color or fruit"
        return "❌ Please provide correct recovery details"
    return render_template_string(STYLE + """
    <h2>Forgot Password</h2>
    <form method="POST">
        <h5>Primary Recovery (username + master key)</h5>
        <input name="username" class="form-control" placeholder="Username"><br>
        <input name="master" class="form-control" placeholder="Master Key"><br>
        <h5>Secondary Recovery (if you forget both)</h5>
        <input name="fav_color" class="form-control" placeholder="Favorite Color"><br>
        <input name="fav_fruit" class="form-control" placeholder="Favorite Fruit"><br>
        <button class="btn btn-warning">Verify</button>
    </form>
    """ + END)

# ---------------- RESET PASSWORD PRIMARY ----------------
@app.route("/reset", methods=["GET","POST"])
def reset():
    if "reset_user" not in session:
        return redirect("/forgot")
    message = ""
    if request.method=="POST":
        new_pass = request.form.get("password","")
        if new_pass:
            conn = get_db()
            c = conn.cursor()
            hashed = generate_password_hash(new_pass)
            c.execute("UPDATE users SET password=? WHERE id=?",(hashed,session["reset_user"]))
            conn.commit()
            session.pop("reset_user")
            return "✅ Password reset successfully! <a href='/login'>Login</a>"
        else:
            message = "❌ Please enter a new password"
    return render_template_string(STYLE + f"""
    <h2>Reset Password</h2>
    <p style="color:red;">{message}</p>
    <form method="POST">
        <input type="password" name="password" class="form-control" placeholder="New Password" required><br>
        <button class="btn btn-success">Set Password</button>
    </form>
    """ + END)

# ---------------- RESET PASSWORD SECONDARY ----------------
@app.route("/reset_sec", methods=["GET","POST"])
def reset_sec():
    if "reset_user_sec" not in session:
        return redirect("/forgot")
    message = ""
    if request.method=="POST":
        new_pass = request.form.get("password","")
        if new_pass:
            conn = get_db()
            c = conn.cursor()
            hashed = generate_password_hash(new_pass)
            c.execute("UPDATE users SET password=? WHERE id=?",(hashed,session["reset_user_sec"]))
            conn.commit()
            session.pop("reset_user_sec")
            return "✅ Password reset successfully! <a href='/login'>Login</a>"
        else:
            message = "❌ Please enter a new password"
    return render_template_string(STYLE + f"""
    <h2>Reset Password</h2>
    <p style="color:red;">{message}</p>
    <form method="POST">
        <input type="password" name="password" class="form-control" placeholder="New Password" required><br>
        <button class="btn btn-success">Set Password</button>
    </form>
    """ + END)

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

if __name__ == "__main__":
    app.run(debug=True)
# -------- complete --------
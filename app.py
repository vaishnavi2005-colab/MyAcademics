from flask import Flask, render_template, request, redirect, url_for, session, g, jsonify,send_file
import sqlite3
from io import BytesIO
from datetime import date,timedelta,datetime
from collections import defaultdict

app = Flask(__name__)
app.secret_key = 'MyAcademics@2025!SecureKey'
DATABASE = "myacademics.db"

def get_db():
    if not hasattr(g, "_database"):
        g._database = sqlite3.connect(DATABASE)
        g._database.row_factory = sqlite3.Row
    return g._database

@app.teardown_appcontext

def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

def check_user(username, password):
    db = get_db()
    cursor = db.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, password))
    return cursor.fetchone()

def get_current_semester(username):
    db = get_db()
    cursor = db.execute("SELECT MAX(semester_no) AS semester_no FROM semester WHERE username = ?", (username,))
    semester = cursor.fetchone()
    return semester["semester_no"] if semester and semester["semester_no"] else None

def get_subjects(username,semester_no):
    db = get_db()
    cursor = db.execute("SELECT subject_name FROM subjects WHERE username = ? AND semester_no = ?", 
                        (username,semester_no))
    return cursor.fetchall()

def get_notes(username, semester_no):
    db = get_db()
    cursor = db.execute("""
        SELECT subject_name, document_name
        FROM notes
        WHERE username = ? AND semester_no = ?
    """, (username, semester_no))
    rows = cursor.fetchall()

    notes_by_subject = {}
    for row in rows:
        subject = row["subject_name"]
        if subject not in notes_by_subject:
            notes_by_subject[subject] = []
        notes_by_subject[subject].append({
            "document_name": row["document_name"]
        })

    return notes_by_subject

def get_tasks(username): 
    db = get_db() 
    cursor = db.execute("SELECT task_name, due_date FROM tasks WHERE username = ?", 
                                (username,)) 
    return cursor.fetchall()

def get_contacts(username): 
    db = get_db() 
    cursor = db.execute("SELECT name, contact_no, email FROM contacts WHERE username = ?", 
                                (username,)) 
    return cursor.fetchall()

def get_notes_by_semester(username, semester_no):
    db = get_db()
    cursor = db.execute(
        "SELECT subject_name, document_name FROM notes WHERE username = ? AND semester_no = ?",
        (username, semester_no)
    )
    return cursor.fetchall()

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if check_user(username, password):
            session["username"] = username
            return redirect(url_for('interface1'))
        return render_template('index.html', error="Invalid username or password")
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = sqlite3.connect('myacademics.db')
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
            conn.commit()
            return redirect(url_for('login'))  
        except sqlite3.IntegrityError:
            error = "Username already exists"
        finally:
            conn.close()

    return render_template('register.html', error=error)

@app.route('/interface1')
def interface1():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template('interface1.html')

@app.route('/interface2', methods=['GET', 'POST'])
def interface2():
    if "username" not in session:
        return redirect(url_for("login"))

    username = session["username"]

    if request.method == "POST":
        semester_no = request.form["semester_no"]
        subject_name = request.form["subject_name"]
        db = get_db()
        db.execute("INSERT OR IGNORE INTO semester (username, semester_no) VALUES (?, ?)", (username, semester_no))
        db.execute("INSERT OR IGNORE INTO subjects (username, semester_no, subject_name) VALUES (?, ?, ?)", 
                   (username, semester_no, subject_name))
        db.commit()
        return redirect(url_for("interface1"))
    
    return render_template('interface2.html')

@app.route('/interface3', methods=['GET', 'POST'])
def interface3():
    if "username" not in session:
        return redirect(url_for("login"))

    username = session["username"]
    current_semester = get_current_semester(username)

    if request.method == "POST":
        subject_name = request.form["subject_name"]
        db = get_db()
        if current_semester:
            db.execute("INSERT OR IGNORE INTO subjects (username, semester_no, subject_name) VALUES (?, ?, ?)", 
                       (username, current_semester, subject_name))
            db.commit() 
            
    subjects = get_subjects(username, current_semester) if current_semester else []
    notes_by_subject = get_notes(username, current_semester) if current_semester else {}
    return render_template('interface3.html', semester=current_semester, notes_by_subject=notes_by_subject, subjects=subjects)

@app.route('/download_notes')
def download_notes():
    if "username" not in session:
        return redirect(url_for("login"))

    username = session["username"]
    subject_name = request.args.get("subject_name")
    document_name = request.args.get("document_name")
    semester_no = get_current_semester(username)

    db = get_db()
    note = db.execute("""
        SELECT document_data
        FROM notes
        WHERE username = ? AND semester_no = ? AND subject_name = ? AND document_name = ?
    """, (username, semester_no, subject_name, document_name)).fetchone()

    if note:
        from flask import send_file
        from io import BytesIO
        return send_file(
            BytesIO(note["document_data"]),
            download_name=document_name,
            as_attachment=True
        )
    return "Note not found", 404

@app.route('/delete_note', methods=['POST'])
def delete_note():
    if "username" not in session:
        return redirect(url_for("login"))

    username = session["username"]
    subject_name = request.form["subject_name"]
    document_name = request.form["document_name"]

    db = get_db()
    db.execute("""
        DELETE FROM notes 
        WHERE username = ? AND subject_name = ? AND document_name = ?
    """, (username, subject_name, document_name))
    db.commit()

    referer = request.headers.get("Referer")
    return redirect(referer or url_for("interface3"))

@app.route('/delete_subject', methods=['POST'])
def delete_subject():
    if "username" not in session:
        return redirect(url_for("login"))
    
    username = session["username"]
    subject_name = request.form["subject_name"]

    db = get_db()

    try:
        cur = db.execute("SELECT MAX(semester_no) as current_semester FROM subjects WHERE username = ?", (username,))
        row = cur.fetchone()
        current_semester = row["current_semester"]

        if current_semester is not None:
            db.execute(
                "DELETE FROM subjects WHERE username = ? AND semester_no = ? AND subject_name = ?",
                (username, current_semester, subject_name)
            )
            db.commit()
    except Exception as e:
        print("Database error during delete:", e)

    return redirect(url_for('interface3'))  

@app.route('/upload_notes', methods=['POST'])
def upload_notes():
    if "username" not in session:
        return redirect(url_for("login"))

    username = session["username"]
    current_semester = get_current_semester(username)
    subject_name = request.form["subject_name"]
    document = request.files["notes"]

    if document and current_semester:
        document_data = document.read()
        document_name = document.filename
        db = get_db()
        db.execute("INSERT INTO notes (username, semester_no, subject_name, document_name, document_data) VALUES (?, ?, ?, ?, ?)", 
                   (username, current_semester, subject_name, document_name, document_data))
        db.commit()
    
    return redirect(url_for("interface3"))

@app.route('/interface4')
def interface4():
    if "username" not in session:
        return redirect(url_for("login"))

    username = session["username"]
    db = get_db()

    tasks = db.execute("SELECT task_name, due_date FROM tasks WHERE username = ?", (username,)).fetchall()
    today = date.today()
    upcoming = today + timedelta(days=3)

    raw_reminders = db.execute("""
        SELECT task_name, due_date 
        FROM tasks 
        WHERE username = ? AND DATE(due_date) BETWEEN DATE(?) AND DATE(?)
        ORDER BY due_date ASC
    """, (username, today, upcoming)).fetchall()

    reminders = []
    for task in raw_reminders:
        due_date = task["due_date"]
        if isinstance(due_date, str):
            due_date = datetime.strptime(due_date, "%Y-%m-%d").date()
            days_left = (due_date - today).days
            reminders.append({
            "task_name": task["task_name"],
            "due_date": due_date.strftime("%Y-%m-%d"),
            "days_left": days_left
        })

    return render_template('interface4.html', tasks=tasks, reminders=reminders)

@app.route('/add_task', methods=['POST'])
def add_task():
    if "username" not in session:
        return redirect(url_for("login"))
    
    if request.method=="POST":
        username = session["username"]
        task_name = request.form["task_name"]
        due_date = request.form["due_date"]
        db = get_db()
        db.execute("INSERT INTO tasks (username, task_name, due_date) VALUES (?, ?, ?)", 
               (username, task_name, due_date))
        db.commit()
        return redirect(url_for("interface4"))
    
    return render_template('interface3.html')

@app.route('/delete_task', methods=['POST'])
def delete_task():
    if "username" not in session:
        return jsonify({"error": "User not logged in"}), 403

    username = session["username"]
    data = request.get_json()
    task_name = data.get("task_name")

    if not task_name:
        return jsonify({"error": "Task name required"}), 400

    db = get_db()
    db.execute("DELETE FROM tasks WHERE username = ? AND task_name = ?", (username, task_name))
    db.commit()

    return jsonify({"message": "Task deleted"})

@app.route('/interface5', methods=['GET', 'POST'])
def interface5():
    if "username" not in session:
        return redirect(url_for("login"))
    
    username = session["username"]
    
    if request.method=="POST":
        name = request.form["name"]
        contact_no = request.form["contact_no"]
        email = request.form["email"]
        db = get_db()
        db.execute("INSERT OR IGNORE INTO contacts (username, name, contact_no, email) VALUES (?, ?, ?, ?)", 
               (username, name, contact_no, email))
        db.commit()
        return redirect(url_for("interface5"))
        
    contacts = get_contacts(username) if username else []
    
    return render_template('interface5.html',contacts = contacts)
 
@app.route('/delete_contact', methods=['POST'])
def delete_contact():
    if "username" not in session:
        return redirect(url_for("login"))
    
    username = session["username"]
    contact_no = request.form["contact_no"]

    db = get_db()
    try:
        db.execute("DELETE FROM contacts WHERE username = ? AND contact_no = ?", (username, contact_no))
        db.commit()
    except Exception as e:
        print("Database error during delete:", e)

    return redirect(url_for('interface5'))

@app.route('/interface6', methods=['GET', 'POST'])
def interface6():
    if "username" not in session:
        return redirect(url_for("login"))

    username = session["username"]
    subjects = []
    notes_by_subject = {}
    semester_no = None

    if request.method == 'POST':
        semester_no = request.form.get('semester_no')
        if semester_no:
            db = get_db()
            subjects = db.execute(
                "SELECT subject_name FROM subjects WHERE username = ? AND semester_no = ?",
                (username, semester_no)
            ).fetchall()

            raw_notes = get_notes_by_semester(username, semester_no)
            
            for note in raw_notes:
                subject = note["subject_name"]
                if subject not in notes_by_subject:
                    notes_by_subject[subject] = []
                notes_by_subject[subject].append(note)

    return render_template(
        "interface6.html",
        subjects=subjects,
        notes_by_subject=notes_by_subject,
        semester_no=semester_no
    )

@app.route("/logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("login"))

if __name__ == '__main__':
    app.run(debug=True) 
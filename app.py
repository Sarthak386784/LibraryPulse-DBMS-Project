#!/usr/bin/env python3
import os, sqlite3, datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from db_setup import DB_PATH, init_database

app = Flask(__name__)
app.secret_key = "librarypulse-secret-key"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def login_required(role=None):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if 'user' not in session:
                return redirect(url_for('login'))
            if role and session.get('role') != role:
                flash("Access denied: Librarian role required.", "danger")
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return wrapper
    return decorator
@app.route('/', methods=['GET', 'POST'])
def login():
    if 'user' in session:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        uname = request.form.get('username', '').strip().lower()
        pw = request.form.get('password', '').strip()
        if uname == 'lib_admin' and pw == 'admin123':
            session['user'] = 'lib_admin'
            session['role'] = 'librarian'
            session['member_id'] = None
            return redirect(url_for('dashboard'))
        conn = get_db()
        mem = conn.execute("SELECT member_id, member_name, username FROM member WHERE username=?", (uname,)).fetchone()
        conn.close()
        if mem and pw == 'mem123':
            session['user'] = mem['username']
            session['member_id'] = mem['member_id']
            session['role'] = 'member'
            return redirect(url_for('dashboard'))
        flash("Invalid credentials. Try lib_admin / admin123 or mem_riya / mem123.", "danger")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required()
def dashboard():
    conn = get_db()
    books = conn.execute("SELECT * FROM v_book_catalog ORDER BY book_id").fetchall()
    cats = conn.execute("SELECT * FROM category ORDER BY cat_id").fetchall()
    authors = conn.execute("SELECT * FROM author ORDER BY author_id").fetchall()

    if session['role'] == 'librarian':
        history = conn.execute("SELECT * FROM v_borrow_history ORDER BY borrow_id DESC").fetchall()
        audits = conn.execute("SELECT * FROM audit_log ORDER BY log_id DESC LIMIT 10").fetchall()
    else:
        history = conn.execute("SELECT * FROM v_borrow_history WHERE member_id=? ORDER BY borrow_id DESC", (session['member_id'],)).fetchall()
        audits = []
    conn.close()

    active_issues = sum(1 for r in history if r['status'] == 'ISSUED')
    total_fines = sum(r['fine_amount'] for r in history)
    return render_template('dashboard.html', books=books, cats=cats, authors=authors,
                           history=history, audits=audits, active_issues=active_issues, total_fines=total_fines)

@app.route('/books/add', methods=['POST'])
@login_required('librarian')
def add_book():
    isbn = request.form['isbn'].strip()
    title = request.form['title'].strip()
    cat_id = int(request.form['cat_id'])
    author_id = int(request.form['author_id'])
    copies = int(request.form['copies'])
    conn = get_db()
    try:
        conn.execute("INSERT INTO book(isbn, title, cat_id, author_id, total_copies, available_copies) VALUES (?,?,?,?,?,?)",
                     (isbn, title, cat_id, author_id, copies, copies))
        conn.commit()
        flash(f"Added '{title}' ({copies} copies).", "success")
    except sqlite3.Error as e:
        conn.rollback()
        flash(f"Error: {e}", "danger")
    finally:
        conn.close()
    return redirect(url_for('dashboard'))

@app.route('/borrow', methods=['POST'])
@login_required()
def borrow_book():
    book_id = int(request.form['book_id'])
    member_id = session['member_id'] if session['role'] == 'member' else 2
    issue_dt = datetime.date.today()
    due_dt = issue_dt + datetime.timedelta(days=14)
    conn = get_db()
    try:
        b = conn.execute("SELECT available_copies, title FROM book WHERE book_id=?", (book_id,)).fetchone()
        if not b or b['available_copies'] <= 0:
            flash("No available copies left.", "warning")
            return redirect(url_for('dashboard'))
        conn.execute("INSERT INTO borrow_log(book_id, member_id, issue_date, due_date, status) VALUES (?,?,?,?, 'ISSUED')",
                     (book_id, member_id, issue_dt.isoformat(), due_dt.isoformat()))
        conn.commit()
        flash(f"Issued '{b['title']}' (Due: {due_dt.isoformat()}).", "success")
    except sqlite3.Error as e:
        conn.rollback()
        flash(f"Transaction rolled back: {e}", "danger")
    finally:
        conn.close()
    return redirect(url_for('dashboard'))

@app.route('/return', methods=['POST'])
@login_required()
def return_book():
    borrow_id = int(request.form['borrow_id'])
    today = datetime.date.today()
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM borrow_log WHERE borrow_id=? AND status='ISSUED'", (borrow_id,)).fetchone()
        if not row:
            flash("Record already returned or not found.", "warning")
            return redirect(url_for('dashboard'))
        due = datetime.date.fromisoformat(row['due_date'])
        late_days = max(0, (today - due).days)
        fine = round(late_days * 5.0, 2)
        conn.execute("UPDATE borrow_log SET status='RETURNED', return_date=?, fine_amount=? WHERE borrow_id=?",
                     (today.isoformat(), fine, borrow_id))
        conn.execute("UPDATE book SET available_copies = available_copies + 1 WHERE book_id=?", (row['book_id'],))
        conn.execute("INSERT INTO audit_log(table_name, action, summary) VALUES ('borrow_log', 'RETURN', ?)",
                     (f"Returned Borrow #{borrow_id} (Book #{row['book_id']}), Fine: ₹{fine}",))
        conn.commit()
        flash(f"Book returned. Fine: ₹{fine:.2f}.", "success")
    except sqlite3.Error as e:
        conn.rollback()
        flash(f"Transaction rolled back: {e}", "danger")
    finally:
        conn.close()
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    init_database()
    print("LibraryPulse running at http://127.0.0.1:5000")
    app.run(host='127.0.0.1', port=5000, debug=False)

#!/usr/bin/env python3
import os
import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "librarypulse-secret-key")


def get_db():
    db_url = os.environ.get("DATABASE_URL")
    if db_url:
        # Render Postgres URLs work directly; sslmode=require if not already present
        if "sslmode=" not in db_url:
            sep = "&" if "?" in db_url else "?"
            db_url = f"{db_url}{sep}sslmode=require"
        return psycopg2.connect(db_url, cursor_factory=RealDictCursor)

    return psycopg2.connect(
        host=os.environ.get("PGHOST", "localhost"),
        port=int(os.environ.get("PGPORT", 5432)),
        dbname=os.environ.get("PGDATABASE", "librarypulse"),
        user=os.environ.get("PGUSER", "postgres"),
        password=os.environ.get("PGPASSWORD", ""),
        cursor_factory=RealDictCursor,
    )


def login_required(role=None):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if "user" not in session:
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                flash("Access denied: Librarian role required.", "danger")
                return redirect(url_for("dashboard"))
            return f(*args, **kwargs)
        return wrapper
    return decorator


@app.route("/", methods=["GET", "POST"])
def login():
    if "user" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        uname = request.form.get("username", "").strip().lower()
        pw = request.form.get("password", "").strip()
        if uname == "lib_admin" and pw == "admin123":
            session["user"] = "lib_admin"
            session["role"] = "librarian"
            session["member_id"] = None
            return redirect(url_for("dashboard"))

        conn = get_db()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT member_id, member_name, username FROM member WHERE username = %s",
                (uname,),
            )
            mem = cur.fetchone()
            cur.close()
        finally:
            conn.close()

        if mem and pw == "mem123":
            session["user"] = mem["username"]
            session["member_id"] = mem["member_id"]
            session["role"] = "member"
            return redirect(url_for("dashboard"))

        flash("Invalid credentials. Try lib_admin / admin123 or mem_riya / mem123.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required()
def dashboard():
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM v_book_catalog ORDER BY book_id")
        books = cur.fetchall()

        cur.execute("SELECT * FROM category ORDER BY cat_id")
        cats = cur.fetchall()

        cur.execute("SELECT * FROM author ORDER BY author_id")
        authors = cur.fetchall()

        if session["role"] == "librarian":
            cur.execute("SELECT * FROM v_borrow_history ORDER BY borrow_id DESC")
            history = cur.fetchall()

            cur.execute("SELECT * FROM audit_log ORDER BY log_id DESC LIMIT 10")
            audits = cur.fetchall()
        else:
            cur.execute(
                "SELECT * FROM v_borrow_history WHERE member_id = %s ORDER BY borrow_id DESC",
                (session["member_id"],),
            )
            history = cur.fetchall()
            audits = []
        cur.close()
    finally:
        conn.close()

    active_issues = sum(1 for r in history if r["status"] == "ISSUED")
    total_fines = sum(float(r["fine_amount"] or 0) for r in history)
    return render_template(
        "dashboard.html",
        books=books,
        cats=cats,
        authors=authors,
        history=history,
        audits=audits,
        active_issues=active_issues,
        total_fines=total_fines,
    )


@app.route("/books/add", methods=["POST"])
@login_required("librarian")
def add_book():
    isbn = request.form["isbn"].strip()
    title = request.form["title"].strip()
    cat_id = int(request.form["cat_id"])
    author_id = int(request.form["author_id"])
    copies = int(request.form["copies"])

    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO book (isbn, title, cat_id, author_id, total_copies, available_copies)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (isbn, title, cat_id, author_id, copies, copies),
        )
        conn.commit()
        cur.close()
        flash(f"Added '{title}' ({copies} copies).", "success")
    except psycopg2.Error as e:
        conn.rollback()
        flash(f"Error: {e}", "danger")
    finally:
        conn.close()
    return redirect(url_for("dashboard"))


@app.route("/borrow", methods=["POST"])
@login_required()
def borrow_book():
    book_id = int(request.form["book_id"])
    member_id = session["member_id"] if session["role"] == "member" else 2
    issue_dt = datetime.date.today()
    due_dt = issue_dt + datetime.timedelta(days=14)

    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT available_copies, title FROM book WHERE book_id = %s",
            (book_id,),
        )
        b = cur.fetchone()
        if not b or b["available_copies"] <= 0:
            flash("No available copies left.", "warning")
            cur.close()
            return redirect(url_for("dashboard"))

        cur.execute(
            """
            INSERT INTO borrow_log (book_id, member_id, issue_date, due_date, status)
            VALUES (%s, %s, %s, %s, 'ISSUED')
            """,
            (book_id, member_id, issue_dt.isoformat(), due_dt.isoformat()),
        )
        conn.commit()
        cur.close()
        flash(f"Issued '{b['title']}' (Due: {due_dt.isoformat()}).", "success")
    except psycopg2.Error as e:
        conn.rollback()
        flash(f"Transaction rolled back: {e}", "danger")
    finally:
        conn.close()
    return redirect(url_for("dashboard"))


@app.route("/return", methods=["POST"])
@login_required()
def return_book():
    borrow_id = int(request.form["borrow_id"])
    today = datetime.date.today()

    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM borrow_log WHERE borrow_id = %s AND status = 'ISSUED'",
            (borrow_id,),
        )
        row = cur.fetchone()
        if not row:
            flash("Record already returned or not found.", "warning")
            cur.close()
            return redirect(url_for("dashboard"))

        due_raw = row["due_date"]
        due = (
            due_raw
            if isinstance(due_raw, datetime.date)
            else datetime.date.fromisoformat(str(due_raw))
        )
        late_days = max(0, (today - due).days)
        fine = round(late_days * 5.0, 2)

        cur.execute(
            "UPDATE borrow_log SET status = 'RETURNED', return_date = %s, fine_amount = %s WHERE borrow_id = %s",
            (today.isoformat(), fine, borrow_id),
        )
        cur.execute(
            "UPDATE book SET available_copies = available_copies + 1 WHERE book_id = %s",
            (row["book_id"],),
        )
        cur.execute(
            "INSERT INTO audit_log (table_name, action, summary) VALUES ('borrow_log', 'RETURN', %s)",
            (f"Returned Borrow #{borrow_id} (Book #{row['book_id']}), Fine: ₹{fine}",),
        )
        conn.commit()
        cur.close()
        flash(f"Book returned. Fine: ₹{fine:.2f}.", "success")
    except psycopg2.Error as e:
        conn.rollback()
        flash(f"Transaction rolled back: {e}", "danger")
    finally:
        conn.close()
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"LibraryPulse running on port {port}")
    app.run(host="0.0.0.0", port=port, debug=False)
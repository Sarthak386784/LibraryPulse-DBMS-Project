-- ============================================================================
-- LibraryPulse — Library Management & Circulation System (Unit 1: 3NF Schema)
-- ============================================================================

PRAGMA foreign_keys = ON;

CREATE TABLE category (
    cat_id INTEGER PRIMARY KEY AUTOINCREMENT,
    cat_name TEXT NOT NULL UNIQUE,
    shelf_code TEXT NOT NULL
);

CREATE TABLE author (
    author_id INTEGER PRIMARY KEY AUTOINCREMENT,
    author_name TEXT NOT NULL UNIQUE,
    country TEXT NOT NULL DEFAULT 'India'
);

CREATE TABLE member (
    member_id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('librarian', 'member')),
    username TEXT NOT NULL UNIQUE,
    joined_on TEXT NOT NULL
);

CREATE TABLE book (
    book_id INTEGER PRIMARY KEY AUTOINCREMENT,
    isbn TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    cat_id INTEGER NOT NULL REFERENCES category(cat_id) ON UPDATE CASCADE,
    author_id INTEGER NOT NULL REFERENCES author(author_id) ON UPDATE CASCADE,
    total_copies INTEGER NOT NULL CHECK (total_copies >= 1),
    available_copies INTEGER NOT NULL CHECK (available_copies >= 0 AND available_copies <= total_copies)
);

CREATE TABLE borrow_log (
    borrow_id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL REFERENCES book(book_id) ON DELETE CASCADE,
    member_id INTEGER NOT NULL REFERENCES member(member_id) ON DELETE CASCADE,
    issue_date TEXT NOT NULL,
    due_date TEXT NOT NULL,
    return_date TEXT,
    fine_amount REAL NOT NULL DEFAULT 0 CHECK (fine_amount >= 0),
    status TEXT NOT NULL DEFAULT 'ISSUED' CHECK (status IN ('ISSUED', 'RETURNED')),
    CHECK (due_date >= issue_date)
);

CREATE TABLE audit_log (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    table_name TEXT NOT NULL,
    action TEXT NOT NULL,
    summary TEXT NOT NULL,
    logged_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Unit 2: Indexes
CREATE INDEX idx_book_title ON book(title);
CREATE INDEX idx_borrow_member_status ON borrow_log(member_id, status);
CREATE INDEX idx_borrow_dates ON borrow_log(issue_date, due_date);

-- Unit 2: Views
CREATE VIEW v_book_catalog AS
SELECT
    b.book_id,
    b.isbn,
    b.title,
    a.author_name,
    c.cat_name,
    c.shelf_code,
    b.total_copies,
    b.available_copies
FROM book b
JOIN author a ON a.author_id = b.author_id
JOIN category c ON c.cat_id = b.cat_id;

CREATE VIEW v_borrow_history AS
SELECT
    bl.borrow_id,
    bl.member_id,
    m.member_name,
    bl.book_id,
    b.title AS book_title,
    bl.issue_date,
    bl.due_date,
    bl.return_date,
    bl.fine_amount,
    bl.status
FROM borrow_log bl
JOIN member m ON m.member_id = bl.member_id
JOIN book b ON b.book_id = bl.book_id;

CREATE VIEW v_member_summary AS
SELECT
    m.member_id,
    m.member_name,
    m.username,
    COUNT(bl.borrow_id) AS total_borrowed,
    SUM(CASE WHEN bl.status = 'ISSUED' THEN 1 ELSE 0 END) AS active_books,
    COALESCE(SUM(bl.fine_amount), 0) AS total_fines
FROM member m
LEFT JOIN borrow_log bl ON bl.member_id = m.member_id
GROUP BY m.member_id, m.member_name, m.username;

-- Unit 3: Triggers
CREATE TRIGGER trg_after_book_insert
AFTER INSERT ON book
BEGIN
    INSERT INTO audit_log(table_name, action, summary)
    VALUES ('book', 'INSERT', 'Added book "' || NEW.title || '" (' || NEW.total_copies || ' copies)');
END;

CREATE TRIGGER trg_after_borrow_insert
AFTER INSERT ON borrow_log
BEGIN
    UPDATE book
    SET available_copies = available_copies - 1
    WHERE book_id = NEW.book_id AND available_copies > 0;

    INSERT INTO audit_log(table_name, action, summary)
    VALUES ('borrow_log', 'ISSUE', 'Member #' || NEW.member_id || ' borrowed Book #' || NEW.book_id || ' (Due ' || NEW.due_date || ')');
END;

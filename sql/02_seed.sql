-- ============================================================================
-- LibraryPulse — Seed Data (Categories, Authors, Members, Books & Borrow Logs)
-- ============================================================================

INSERT INTO category (cat_name, shelf_code) VALUES
('Database Systems', 'A-01'),
('Algorithms & CS', 'A-02'),
('Software Engineering', 'B-01'),
('Fiction & Classics', 'C-04');

INSERT INTO author (author_name, country) VALUES
('Raghu Ramakrishnan', 'USA'),
('Thomas H. Cormen', 'USA'),
('Martin Kleppmann', 'UK'),
('George Orwell', 'UK');

INSERT INTO member (member_name, email, role, username, joined_on) VALUES
('Aarav Librarian', 'admin@librarypulse.org', 'librarian', 'lib_admin', '2025-01-10'),
('Riya Sharma', 'riya@librarypulse.org', 'member', 'mem_riya', '2026-02-14'),
('Kabir Verma', 'kabir@librarypulse.org', 'member', 'mem_kabir', '2026-03-05'),
('Neha Gupta', 'neha@librarypulse.org', 'member', 'mem_neha', '2026-04-20');

INSERT INTO book (isbn, title, cat_id, author_id, total_copies, available_copies) VALUES
('978-0072465631', 'Database Management Systems', 1, 1, 5, 5),
('978-0262033848', 'Introduction to Algorithms', 2, 2, 4, 4),
('978-1449373320', 'Designing Data-Intensive Applications', 3, 3, 3, 3),
('978-0451524935', '1984', 4, 4, 6, 6);

INSERT INTO borrow_log (book_id, member_id, issue_date, due_date, return_date, fine_amount, status) VALUES
(1, 2, '2026-10-01', '2026-10-15', '2026-10-14', 0.0, 'RETURNED'),
(2, 3, '2026-11-01', '2026-11-15', NULL, 0.0, 'ISSUED'),
(4, 4, '2026-11-03', '2026-11-17', NULL, 0.0, 'ISSUED');

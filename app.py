from flask import Flask, redirect, render_template_string, request
from datetime import date
from pathlib import Path
import sqlite3

app = Flask(__name__)
DB_PATH = Path(__file__).resolve().parent / "library"

def init_db():
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
                           CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                           title TEXT NOT NULL, author TEXT NOT NULL, isbn TEXT, copies INTEGER NOT NULL DEFAULT 1)
                           """)
        
        connection.execute("""
                           CREATE TABLE IF NOT EXISTS loans (
                               id INTEGER PRIMARY KEY AUTOINCREMENT, book_id NOT NULL, borrower TEXT NOT NULL, issue_date TEXT NOT NULL, return_date TEXT, FOREIGN KEY (book_id)REFERENCES books(id)
                               )
                               """)
        
PAGE = """<!doctype html>
<html>
<head><title>Library Management System</title>
<link rel="stylesheet" href="/static/style.css">
</head>
<body>
<h1>Library Management System</h1>
<h2>Add a Book</h2>
<form action="/add-book" method="post">
<input type="text" name="title" placeholder="Book title" required>
<input type="text" name="author" placeholder="Author" required>
<input type="text" name="isbn" placeholder="ISBN (optional)">
<input type="number" name="copies" min="1" value="1" required>
<button type="submit">Add Book</button>
</form>
<h2> Search for a Book</h2>
<form action="/" method="get">
<input type="text" name="q" placeholder="Search by title or author">
<button type="submit">Search</button>
</form>
<h2>Library Statistics</h2>
<ul>
<li>Total book titles: {{ total_titles }}</li>
<li>Total copies: {{ total_copies }}</li>
<li>Copies available: {{ available_copies }}</li>
<li>Books currently loaned: {{ active_loans }}</li>
</ul>
<h2>Books</h2>
{% if books %}
<ul>{% for book in books %}
<li>{{ book[1] }} by {{ book[2] }} - ISBN: {{ book[3] or "Not entered" }} - Copies: {{ book[4] }}
<form action="/issue-book/{{ book[0] }}" method="post">
<input type = "text" name="borrower" placeholder="Borrower name" required>
<button type="submit">Issue Book</button>
</form>
</li>
{% endfor %}</ul>
{% else %}
<p>No books available yet.</p>
{% endif %}

<h2>Loans currently out</h2>
<ul>
{% for loan in loans %}
<li>{{ loan[2] }} - {{ loan[3] }} - Issued: {{ loan[4] }} 
<form action="/return-book/{{ loan[0] }}" method="post">
<button type="submit">Return Book</button>
</form>
</li>
{% endfor %}
</ul>
</body>
</html>
""" 

@app.route("/")
def index():
    search_term = request.args.get("q", "").strip()
    with sqlite3.connect(DB_PATH) as connection:
        if search_term: books = connection.execute(""" 
                                                   SELECT id, title, author, isbn, copies FROM books WHERE title LIKE ? OR author LIKE ? ORDER BY title""",
                                                   (f"%{search_term}%", f"%{search_term}%"),).fetchall()
        else: books = connection.execute("SELECT id, title, author, isbn, copies FROM books ORDER BY title").fetchall()
        loans = connection.execute("""SELECT loans.id, loans.book_id, books.title, loans.borrower, loans.issue_date, loans.return_date FROM loans JOIN books ON books.id = loans.book_id WHERE loans.return_date is NULL ORDER BY loans.id DESC """).fetchall()
        total_titles = connection.execute("SELECT COUNT(*) FROM books").fetchone()[0]
        total_copies = connection.execute("SELECT COALESCE(SUM(copies), 0) FROM books").fetchone()[0]
        active_loans = connection.execute("SELECT COUNT(*) FROM loans WHERE return_date IS NULL").fetchone()[0] 
        available_copies = total_copies - active_loans
    return render_template_string(PAGE, books=books, loans=loans, q=search_term, total_titles=total_titles, total_copies=total_copies, active_loans=active_loans, available_copies=available_copies)

@app.route("/add-book", methods=["POST"])
def add_book():
    title = request.form["title"].strip()
    author = request.form["author"].strip()
    isbn = request.form["isbn"].strip()
    copies = int(request.form["copies"])

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("INSERT INTO books (title, author, isbn, copies) VALUES (?, ?, ?, ?)", (title, author, isbn, copies))

    return redirect("/")

@app.route("/issue-book/<int:book_id>", methods=["POST"])
def issue_book(book_id):
    borrower = request.form["borrower"].strip()
    today = date.today().isoformat()

    with sqlite3.connect(DB_PATH) as connection:
        book = connection.execute(
            "SELECT copies FROM books WHERE id = ?", (book_id,)
        ).fetchone()
        active_loans = connection.execute(
            "SELECT COUNT(*) FROM loans WHERE book_id = ? AND return_date IS NULL",
            (book_id,),
        ).fetchone()[0]

        if book and active_loans < book[0] and borrower:
            connection.execute(
                "INSERT INTO loans (book_id, borrower, issue_date) VALUES (?, ?, ?)",
                (book_id, borrower, today),
            )
    return redirect("/")

@app.route("/return-book/<int:loan_id>", methods=["POST"])
def return_book(loan_id):
    today = date.today().isoformat()
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            "UPDATE loans SET return_date = ? WHERE id = ? AND return_date IS NULL",
            (today, loan_id)
        )
        return redirect("/")


init_db()

if __name__ == "__main__":
    app.run(debug=True,
use_reloader=False)

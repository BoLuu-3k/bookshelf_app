from flask import Flask, render_template, request, redirect, url_for
from models import db, Book, ReadingSession, Note, Tag

app = Flask(__name__)

# Cấu hình SQLite (file DB sẽ nằm ở instance/bookshelf.db)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///bookshelf.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# Tự động tạo 7 bảng nếu chưa tồn tại
with app.app_context():
    db.create_all()

@app.route('/')
def index():
    status_filter = request.args.get('status')
    if status_filter:
        books = Book.query.filter_by(status=status_filter).order_by(Book.created_at.desc()).all()
    else:
        books = Book.query.order_by(Book.created_at.desc()).all()
    return render_template('index.html', books=books, current_status=status_filter)

@app.route('/books/add', methods=['POST'])
def add_book():
    title = request.form.get('title')
    author = request.form.get('author')
    total_pages = request.form.get('total_pages', type=int) or 0
    status = request.form.get('status', 'to_read')

    if title:
        new_book = Book(title=title, author=author, total_pages=total_pages, status=status)
        db.session.add(new_book)
        db.session.commit()

    return redirect(url_for('index'))

@app.route('/books/<int:book_id>')
def book_detail(book_id):
    book = Book.query.get_or_404(book_id)
    return render_template('book_detail.html', book=book)

if __name__ == '__main__':
    app.run(debug=True)
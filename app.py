import re
from datetime import date
import markdown
from flask import Flask, render_template, request, redirect, url_for
from models import db, Book, ReadingSession, Note, Tag
from collections import defaultdict

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///bookshelf.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

with app.app_context():
    db.create_all()

# --- HÀM HỖ TRỢ ---
def get_or_create_tags(tag_string):
    """Tách chuỗi 'kinh tế, tâm lý' thành danh sách các đối tượng Tag."""
    if not tag_string:
        return []
    tag_names = [t.strip().lower() for t in tag_string.split(',') if t.strip()]
    tags = []
    for name in set(tag_names):
        tag = Tag.query.filter_by(name=name).first()
        if not tag:
            tag = Tag(name=name)
            db.session.add(tag)
        tags.append(tag)
    return tags

def sync_note_links(note):
    """Quét cú pháp [[Tên note]] trong content và tự động cập nhật bảng note_links."""
    # Xóa toàn bộ outgoing links cũ của note này trước khi quét lại
    note.outgoing_links = []
    linked_titles = re.findall(r'\[\[(.*?)\]\]', note.content)
    for title in set(linked_titles):
        target = Note.query.filter(db.func.lower(Note.title) == title.strip().lower()).first()
        if target and target.id != note.id:
            note.outgoing_links.append(target)

def render_note_html(content):
    """Chuyển Markdown sang HTML và biến [[Tên note]] thành thẻ <a> bấm được."""
    def replace_link(match):
        title = match.group(1).strip()
        target = Note.query.filter(db.func.lower(Note.title) == title.lower()).first()
        if target:
            url = url_for('book_detail', book_id=target.book_id) + f"#note-{target.id}"
            return f'<a href="{url}" style="color: #2563eb; font-weight: 500;">[[{title}]]</a>'
        return f'<span style="color: #94a3b8;">[[{title}]]</span>'

    processed = re.sub(r'\[\[(.*?)\]\]', replace_link, content)
    return markdown.markdown(processed)

# --- ROUTES ---
@app.route('/')
def index():
    status_filter = request.args.get('status')
    tag_filter = request.args.get('tag')
    q = request.args.get('q', '').strip()

    query = Book.query

    if status_filter:
        query = query.filter_by(status=status_filter)
    if tag_filter:
        query = query.join(Book.tags).filter(Tag.name == tag_filter)
    if q:
        query = query.filter(
            (Book.title.ilike(f'%{q}%')) | (Book.author.ilike(f'%{q}%'))
        )

    books = query.order_by(Book.created_at.desc()).all()
    all_tags = Tag.query.order_by(Tag.name).all()

    return render_template(
        'index.html',
        books=books,
        all_tags=all_tags,
        current_status=status_filter,
        current_tag=tag_filter,
        search_query=q
    )

@app.route('/books/add', methods=['POST'])
def add_book():
    title = request.form.get('title')
    author = request.form.get('author')
    total_pages = request.form.get('total_pages', type=int) or 0
    status = request.form.get('status', 'to_read')
    tag_input = request.form.get('tags', '')

    if title:
        new_book = Book(title=title, author=author, total_pages=total_pages, status=status)
        new_book.tags = get_or_create_tags(tag_input)
        db.session.add(new_book)
        db.session.commit()

    return redirect(url_for('index'))

@app.route('/books/<int:book_id>/delete', methods=['POST'])
def delete_book(book_id):
    book = Book.query.get_or_404(book_id)
    db.session.delete(book)
    db.session.commit()
    return redirect(url_for('index'))

@app.route('/books/<int:book_id>')
def book_detail(book_id):
    book = Book.query.get_or_404(book_id)
    sessions = ReadingSession.query.filter_by(book_id=book_id).order_by(ReadingSession.session_date.desc(), ReadingSession.id.desc()).all()
    notes = Note.query.filter_by(book_id=book_id).order_by(Note.created_at.desc()).all()
    all_note_titles = [n.title for n in Note.query.all()]

    for note in notes:
        note.html_content = render_note_html(note.content)

    current_page = max((s.end_page for s in sessions), default=0)

    return render_template(
        'book_detail.html',
        book=book,
        sessions=sessions,
        notes=notes,
        current_page=current_page,
        all_note_titles=all_note_titles
    )

@app.route('/books/<int:book_id>/sessions/add', methods=['POST'])
def add_session(book_id):
    book = Book.query.get_or_404(book_id)
    start_page = request.form.get('start_page', type=int) or 0
    end_page = request.form.get('end_page', type=int) or 0
    duration_minutes = request.form.get('duration_minutes', type=int)
    summary = request.form.get('summary')

    if end_page >= start_page:
        new_session = ReadingSession(
            book_id=book.id,
            session_date=date.today(),
            start_page=start_page,
            end_page=end_page,
            duration_minutes=duration_minutes,
            summary=summary
        )
        db.session.add(new_session)

        if book.total_pages and end_page >= book.total_pages:
            book.status = 'completed'
        elif book.status == 'to_read':
            book.status = 'reading'

        db.session.commit()

    return redirect(url_for('book_detail', book_id=book.id))

@app.route('/sessions/<int:session_id>/delete', methods=['POST'])
def delete_session(session_id):
    session = ReadingSession.query.get_or_404(session_id)
    book_id = session.book_id
    db.session.delete(session)
    db.session.commit()
    return redirect(url_for('book_detail', book_id=book_id))

@app.route('/books/<int:book_id>/notes/add', methods=['POST'])
def add_note(book_id):
    book = Book.query.get_or_404(book_id)
    title = request.form.get('title')
    page_reference = request.form.get('page_reference')
    content = request.form.get('content', '')
    tag_input = request.form.get('tags', '')

    if title:
        new_note = Note(
            book_id=book.id,
            title=title,
            page_reference=page_reference,
            content=content
        )
        new_note.tags = get_or_create_tags(tag_input)
        db.session.add(new_note)
        db.session.flush()  # Lấy ID của note mới trước khi sync link
        sync_note_links(new_note)
        db.session.commit()

    return redirect(url_for('book_detail', book_id=book.id))

@app.route('/notes/<int:note_id>/delete', methods=['POST'])
def delete_note(note_id):
    note = Note.query.get_or_404(note_id)
    book_id = note.book_id
    db.session.delete(note)
    db.session.commit()
    return redirect(url_for('book_detail', book_id=book_id))
@app.route('/stats')
def stats():
    # 1. Thống kê sách theo trạng thái
    total_books = Book.query.count()
    to_read_count = Book.query.filter_by(status='to_read').count()
    reading_count = Book.query.filter_by(status='reading').count()
    completed_count = Book.query.filter_by(status='completed').count()

    # 2. Thống kê từ reading_sessions
    sessions = ReadingSession.query.all()
    total_pages_read = sum((s.end_page - s.start_page) for s in sessions if s.end_page >= s.start_page)
    total_minutes = sum((s.duration_minutes or 0) for s in sessions)
    total_hours = round(total_minutes / 60, 1)

    # Gom số trang đọc theo từng tháng (YYYY-MM)
    pages_by_month = defaultdict(int)
    for s in sessions:
        month_key = s.session_date.strftime('%Y-%m')
        pages_by_month[month_key] += max(0, s.end_page - s.start_page)

    sorted_months = sorted(pages_by_month.keys())
    chart_labels = sorted_months
    chart_values = [pages_by_month[m] for m in sorted_months]

    # 3. Thống kê ghi chú & tags
    total_notes = Note.query.count()
    all_tags = Tag.query.all()
    tag_stats = sorted(
        [{'name': t.name, 'count': len(t.books) + len(t.notes)} for t in all_tags],
        key=lambda x: x['count'],
        reverse=True
    )[:10]  # Top 10 tag

    return render_template(
        'stats.html',
        total_books=total_books,
        to_read_count=to_read_count,
        reading_count=reading_count,
        completed_count=completed_count,
        total_pages_read=total_pages_read,
        total_minutes=total_minutes,
        total_hours=total_hours,
        total_notes=total_notes,
        chart_labels=chart_labels,
        chart_values=chart_values,
        tag_stats=tag_stats
    )
if __name__ == '__main__':
    app.run(debug=True)
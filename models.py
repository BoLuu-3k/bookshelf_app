from datetime import datetime, date
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# 5. Bảng trung gian book_tags (N - N)
book_tags = db.Table(
    'book_tags',
    db.Column('book_id', db.Integer, db.ForeignKey('books.id', ondelete='CASCADE'), primary_key=True),
    db.Column('tag_id', db.Integer, db.ForeignKey('tags.id', ondelete='CASCADE'), primary_key=True)
)

# 6. Bảng trung gian note_tags (N - N)
note_tags = db.Table(
    'note_tags',
    db.Column('note_id', db.Integer, db.ForeignKey('notes.id', ondelete='CASCADE'), primary_key=True),
    db.Column('tag_id', db.Integer, db.ForeignKey('tags.id', ondelete='CASCADE'), primary_key=True)
)

# 7. Bảng trung gian note_links (N - N tự liên kết)
note_links = db.Table(
    'note_links',
    db.Column('source_note_id', db.Integer, db.ForeignKey('notes.id', ondelete='CASCADE'), primary_key=True),
    db.Column('target_note_id', db.Integer, db.ForeignKey('notes.id', ondelete='CASCADE'), primary_key=True),
    db.Column('created_at', db.DateTime, default=datetime.utcnow)
)

# 1. Bảng books
class Book(db.Model):
    __tablename__ = 'books'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    author = db.Column(db.String(255))
    isbn = db.Column(db.String(20), unique=True)
    cover_url = db.Column(db.Text)
    total_pages = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), nullable=False, default='to_read') # to_read | reading | completed | dropped
    rating = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Quan hệ 1 - N
    reading_sessions = db.relationship('ReadingSession', backref='book', cascade='all, delete-orphan', lazy=True)
    notes = db.relationship('Note', backref='book', cascade='all, delete-orphan', lazy=True)
    # Quan hệ N - N
    tags = db.relationship('Tag', secondary=book_tags, back_populates='books')

# 2. Bảng reading_sessions
class ReadingSession(db.Model):
    __tablename__ = 'reading_sessions'
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id', ondelete='CASCADE'), nullable=False)
    session_date = db.Column(db.Date, nullable=False, default=date.today)
    start_page = db.Column(db.Integer, nullable=False)
    end_page = db.Column(db.Integer, nullable=False)
    duration_minutes = db.Column(db.Integer)
    summary = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# 3. Bảng notes
class Note(db.Model):
    __tablename__ = 'notes'
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id', ondelete='CASCADE'), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False, default='')
    page_reference = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Quan hệ N - N với tags
    tags = db.relationship('Tag', secondary=note_tags, back_populates='notes')

    # Quan hệ N - N tự liên kết qua note_links
    outgoing_links = db.relationship(
        'Note',
        secondary=note_links,
        primaryjoin=(note_links.c.source_note_id == id),
        secondaryjoin=(note_links.c.target_note_id == id),
        backref=db.backref('incoming_links', lazy='dynamic'),
        lazy='dynamic'
    )

# 4. Bảng tags
class Tag(db.Model):
    __tablename__ = 'tags'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    color = db.Column(db.String(7), default='#64748B')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    books = db.relationship('Book', secondary=book_tags, back_populates='tags')
    notes = db.relationship('Note', secondary=note_tags, back_populates='tags')
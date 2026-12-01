"""Hiệu sách MinKa - bài thực hành tổng hợp Chương 5–6.
Khởi động: python app.py | dữ liệu mẫu: flask --app app seed
"""
import os
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect, FlaskForm
from flask_wtf.file import FileField, FileAllowed
from sqlalchemy import String, ForeignKey, Numeric, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from werkzeug.utils import secure_filename
from wtforms import StringField, TextAreaField, RadioField, SelectField, IntegerField, DecimalField, SubmitField
from wtforms.validators import DataRequired, InputRequired, Length, Optional, Email, Regexp, NumberRange

BASE_DIR = Path(__file__).resolve().parent
class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)
csrf = CSRFProtect()
app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get('SECRET_KEY', 'local-development-only-change-me'),
    SQLALCHEMY_DATABASE_URI='sqlite:///bookstore.db',
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    MAX_CONTENT_LENGTH=2 * 1024 * 1024 + 100_000,
    UPLOAD_FOLDER=str(BASE_DIR / 'static' / 'uploads'),
)
db.init_app(app)
csrf.init_app(app)

class Category(db.Model):
    __tablename__ = 'categories'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(String(255))
    books: Mapped[list['Book']] = relationship(back_populates='category')

class Book(db.Model):
    __tablename__ = 'books'
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    author: Mapped[str] = mapped_column(String(120), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(150))
    publish_year: Mapped[int | None] = mapped_column()
    description: Mapped[str | None] = mapped_column(String(2000))
    cover: Mapped[str | None] = mapped_column(String(255))
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    stock: Mapped[int] = mapped_column(default=0, nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey('categories.id'), nullable=False)
    category: Mapped['Category'] = relationship(back_populates='books')
    order_items: Mapped[list['OrderItem']] = relationship(back_populates='book')

class Order(db.Model):
    __tablename__ = 'orders'
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(String(10), nullable=False)
    email: Mapped[str | None] = mapped_column(String(150))
    address: Mapped[str] = mapped_column(String(300), nullable=False)
    note: Mapped[str | None] = mapped_column(String(1000))
    payment_method: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default='Chờ xác nhận', nullable=False)
    shipping_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    items: Mapped[list['OrderItem']] = relationship(back_populates='order', cascade='all, delete-orphan')
    history: Mapped[list['OrderHistory']] = relationship(back_populates='order', cascade='all, delete-orphan', order_by='OrderHistory.changed_at')

class OrderItem(db.Model):
    __tablename__ = 'order_items'
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id'), nullable=False)
    book_id: Mapped[int] = mapped_column(ForeignKey('books.id'), nullable=False)
    title_at_order: Mapped[str] = mapped_column(String(200), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    quantity: Mapped[int] = mapped_column(nullable=False)
    order: Mapped['Order'] = relationship(back_populates='items')
    book: Mapped['Book'] = relationship(back_populates='order_items')

class OrderHistory(db.Model):
    __tablename__ = 'order_history'
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id'), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc), nullable=False)
    order: Mapped['Order'] = relationship(back_populates='history')

class CheckoutForm(FlaskForm):
    customer_name = StringField('Họ và tên', validators=[DataRequired(), Length(max=100)])
    phone = StringField('Số điện thoại', validators=[DataRequired(), Regexp(r'^0\d{9}$', message='Số điện thoại phải có 10 chữ số, bắt đầu bằng 0.')])
    email = StringField('Email (không bắt buộc)', validators=[Optional(), Email(), Length(max=150)])
    address = StringField('Địa chỉ giao hàng', validators=[DataRequired(), Length(max=300)])
    note = TextAreaField('Ghi chú', validators=[Optional(), Length(max=1000)])
    payment_method = RadioField('Thanh toán', choices=[('cod', 'Tiền mặt khi nhận hàng'), ('bank', 'Chuyển khoản')], default='cod', validators=[DataRequired()])
    submit = SubmitField('Xác nhận đặt hàng')

class BookForm(FlaskForm):
    title = StringField('Tên sách', validators=[DataRequired(), Length(max=200)])
    author = StringField('Tác giả', validators=[DataRequired(), Length(max=120)])
    category_id = SelectField('Danh mục', coerce=int, validators=[DataRequired()])
    publisher = StringField('Nhà xuất bản', validators=[Optional(), Length(max=150)])
    publish_year = IntegerField('Năm xuất bản', validators=[Optional(), NumberRange(min=1900, max=datetime.now().year)])
    price = DecimalField('Giá (đồng)', places=2, validators=[DataRequired(), NumberRange(min=1000, max=9999999999)])
    stock = IntegerField('Tồn kho', validators=[InputRequired(), NumberRange(min=0)])
    description = TextAreaField('Mô tả', validators=[Optional(), Length(max=2000)])
    cover = FileField('Ảnh bìa', validators=[Optional(), FileAllowed(['jpg', 'jpeg', 'png', 'webp'], 'Chỉ nhận JPG, PNG, WEBP.')])
    submit = SubmitField('Lưu sách')

# Session chỉ lưu ID sách và số lượng, luôn lấy giá mới từ database.
def cart_dict():
    return session.get('cart', {})

def cart_data():
    entries = []
    for sid, qty in cart_dict().items():
        book = db.session.get(Book, int(sid)) if str(sid).isdigit() else None
        if book and isinstance(qty, int) and qty > 0:
            entries.append({'book': book, 'qty': qty, 'line_total': book.price * qty})
    subtotal = sum((entry['line_total'] for entry in entries), Decimal('0'))
    shipping = Decimal('0') if subtotal >= 200000 or not entries else Decimal('20000')
    return entries, subtotal, shipping

@app.context_processor
def inject_common():
    return {'cart_count': sum(q for q in cart_dict().values() if isinstance(q, int) and q > 0), 'money': lambda n: f'{n:,.0f} đ', 'pending_count': db.session.scalar(select(func.count(Order.id)).where(Order.status == 'Chờ xác nhận')) or 0}

@app.route('/')
def home():
    return redirect(url_for('shop_books'))

@app.get('/books')
def shop_books():
    q = request.args.get('q', '').strip()
    cat = request.args.get('category_id', type=int)
    stmt = select(Book).order_by(Book.id.desc())
    if q:
        stmt = stmt.where(or_(Book.title.ilike(f'%{q}%'), Book.author.ilike(f'%{q}%')))
    if cat:
        stmt = stmt.where(Book.category_id == cat)
    books = db.session.scalars(stmt).all()
    return render_template('shop_books.html', books=books, categories=db.session.scalars(select(Category).order_by(Category.name)).all(), q=q, selected_category=cat)

@app.get('/books/<int:book_id>')
def book_detail(book_id):
    book = db.get_or_404(Book, book_id)
    available = max(0, book.stock - cart_dict().get(str(book.id), 0))
    return render_template('book_detail.html', book=book, available=available)

@app.post('/cart/add/<int:book_id>')
def cart_add(book_id):
    book = db.get_or_404(Book, book_id)
    try:
        qty = int(request.form.get('quantity', 1))
    except ValueError:
        qty = 0
    cart = dict(cart_dict())
    if qty < 1 or cart.get(str(book_id), 0) + qty > book.stock:
        flash('Số lượng không hợp lệ hoặc vượt quá tồn kho.', 'danger')
    else:
        cart[str(book_id)] = cart.get(str(book_id), 0) + qty
        session['cart'] = cart
        flash(f'Đã thêm {qty} × {book.title} vào giỏ hàng.', 'success')
    # Quay lại trang an toàn thuộc chính site, không dùng URL ngoài.
    next_url = request.form.get('next', '')
    if next_url.startswith('/') and not next_url.startswith('//') and not next_url.startswith('/\\'):
        return redirect(next_url)
    return redirect(url_for('book_detail', book_id=book_id))

@app.get('/cart')
def cart_page():
    entries, subtotal, _ = cart_data()
    return render_template('cart.html', entries=entries, subtotal=subtotal)

@app.post('/cart/<int:book_id>/<action>')
def cart_change(book_id, action):
    cart = dict(cart_dict())
    sid = str(book_id)
    book = db.session.get(Book, book_id)
    if action == 'clear':
        abort(404)
    if action == 'remove':
        cart.pop(sid, None)
    elif action == 'plus':
        if not book or cart.get(sid, 0) >= book.stock:
            flash('Không thể tăng, đã đạt tồn kho.', 'danger')
        else:
            cart[sid] = cart.get(sid, 0) + 1
    elif action == 'minus':
        if sid in cart:
            cart[sid] -= 1
            if cart[sid] < 1:
                cart.pop(sid)
    else:
        abort(404)
    session['cart'] = cart
    return redirect(url_for('cart_page'))

@app.post('/cart/clear')
def cart_clear():
    session.pop('cart', None)
    flash('Đã xoá giỏ hàng.', 'info')
    return redirect(url_for('cart_page'))

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    entries, subtotal, shipping = cart_data()
    if not entries:
        flash('Giỏ hàng trống, hãy chọn sách trước.', 'warning')
        return redirect(url_for('cart_page'))
    form = CheckoutForm()
    if form.validate_on_submit():
        try:
            # Điều kiện cập nhật tồn kho đảm bảo không trừ thành số âm.
            order = Order(customer_name=form.customer_name.data.strip(), phone=form.phone.data.strip(), email=(form.email.data or '').strip() or None, address=form.address.data.strip(), note=form.note.data or '', payment_method=form.payment_method.data, total=subtotal + shipping, shipping_fee=shipping)
            db.session.add(order)
            db.session.flush()
            for entry in entries:
                book = entry['book']
                qty = entry['qty']
                result = db.session.execute(update(Book).where(Book.id == book.id, Book.stock >= qty).values(stock=Book.stock - qty).execution_options(synchronize_session=False))
                if result.rowcount != 1:
                    raise ValueError(f'Sách "{book.title}" không còn đủ hàng.')
                db.session.add(OrderItem(order_id=order.id, book_id=book.id, title_at_order=book.title, unit_price=book.price, quantity=qty))
            db.session.add(OrderHistory(order_id=order.id, status=order.status))
            db.session.commit()
            session.pop('cart', None)
            flash('Đặt hàng thành công!', 'success')
            return redirect(url_for('order_success', order_id=order.id))
        except (ValueError, IntegrityError) as exc:
            db.session.rollback()
            flash(str(exc) if isinstance(exc, ValueError) else 'Có lỗi khi lưu đơn hàng.', 'danger')
            return redirect(url_for('cart_page'))
    return render_template('checkout.html', entries=entries, subtotal=subtotal, shipping=shipping, total=subtotal + shipping, form=form)

@app.get('/orders/<int:order_id>')
def order_success(order_id):
    # Trang bài tập không có đăng nhập khách; thực tế cần mã tra cứu bí mật.
    order = db.get_or_404(Order, order_id)
    return render_template('order_success.html', order=order)

@app.get('/admin')
def admin_home():
    this_month = datetime.now().strftime('%Y-%m')
    revenue = db.session.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(Order.status == 'Hoàn tất', func.strftime('%Y-%m', Order.created_at) == this_month))
    return render_template('admin_dashboard.html', book_count=db.session.scalar(select(func.count(Book.id))) or 0, pending_count=db.session.scalar(select(func.count(Order.id)).where(Order.status == 'Chờ xác nhận')) or 0, revenue=revenue, low_stock=db.session.scalars(select(Book).where(Book.stock <= 5).order_by(Book.stock)).all(), newest_orders=db.session.scalars(select(Order).order_by(Order.id.desc()).limit(5)).all())

@app.get('/admin/books')
def admin_books():
    q = request.args.get('q', '').strip()
    cat = request.args.get('category_id', type=int)
    inventory = request.args.get('stock', '')
    stmt = select(Book).order_by(Book.id.desc())
    if q:
        stmt = stmt.where(or_(Book.title.ilike(f'%{q}%'), Book.author.ilike(f'%{q}%')))
    if cat:
        stmt = stmt.where(Book.category_id == cat)
    if inventory == 'available': stmt = stmt.where(Book.stock > 0)
    if inventory == 'low': stmt = stmt.where(Book.stock <= 5)
    if inventory == 'out': stmt = stmt.where(Book.stock == 0)
    page = request.args.get('page', 1, type=int)
    pagination = db.paginate(stmt, page=max(page, 1), per_page=5, error_out=False)
    return render_template('admin_books.html', pagination=pagination, categories=db.session.scalars(select(Category).order_by(Category.name)).all(), q=q, cat=cat, inventory=inventory)

def save_cover(upload):
    if not upload or not upload.filename:
        return None
    from PIL import Image, UnidentifiedImageError
    from io import BytesIO
    payload = upload.read()
    if len(payload) > 2 * 1024 * 1024:
        raise ValueError('Ảnh vượt quá 2 MB.')
    try:
        pic = Image.open(BytesIO(payload))
        pic.verify()
        pic = Image.open(BytesIO(payload))
        if pic.format not in ('JPEG', 'PNG', 'WEBP'):
            raise ValueError('Chỉ chấp nhận ảnh JPG, PNG hoặc WEBP.')
    except (UnidentifiedImageError, OSError):
        raise ValueError('File ảnh không hợp lệ.')
    ext = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp'}[pic.format]
    name = uuid.uuid4().hex + ext
    target = Path(app.config['UPLOAD_FOLDER']) / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return name

def book_form_choices(form):
    form.category_id.choices = [(c.id, c.name) for c in db.session.scalars(select(Category).order_by(Category.name))]

@app.route('/admin/books/new', methods=['GET', 'POST'])
def admin_book_new():
    form = BookForm()
    book_form_choices(form)
    if form.validate_on_submit():
        title = form.title.data.strip()
        if db.session.scalar(select(Book.id).where(func.lower(Book.title) == title.lower())):
            form.title.errors.append('Tên sách đã tồn tại.')
        else:
            cover = None
            try:
                cover = save_cover(form.cover.data)
                book = Book(title=title, author=form.author.data.strip(), publisher=form.publisher.data or '', publish_year=form.publish_year.data, description=form.description.data or '', price=form.price.data, stock=form.stock.data, category_id=form.category_id.data, cover=cover)
                db.session.add(book)
                db.session.commit()
                flash('Thêm sách thành công.', 'success')
                return redirect(url_for('admin_books'))
            except (ValueError, IntegrityError) as exc:
                db.session.rollback()
                if cover: (Path(app.config['UPLOAD_FOLDER']) / cover).unlink(missing_ok=True)
                flash(str(exc) if isinstance(exc, ValueError) else 'Lỗi dữ liệu.', 'danger')
    return render_template('admin_book_form.html', form=form, book=None)

@app.route('/admin/books/<int:book_id>/edit', methods=['GET', 'POST'])
def admin_book_edit(book_id):
    book = db.get_or_404(Book, book_id)
    form = BookForm(obj=book)
    book_form_choices(form)
    if form.validate_on_submit():
        title = form.title.data.strip()
        duplicate = db.session.scalar(select(Book.id).where(func.lower(Book.title) == title.lower(), Book.id != book.id))
        if duplicate:
            form.title.errors.append('Tên sách đã tồn tại.')
        else:
            new_cover = None
            old_cover = book.cover
            try:
                new_cover = save_cover(form.cover.data)
                book.title = title
                book.author = form.author.data.strip()
                book.publisher = form.publisher.data or ''
                book.publish_year = form.publish_year.data
                book.description = form.description.data or ''
                book.price = form.price.data
                book.stock = form.stock.data
                book.category_id = form.category_id.data
                if new_cover: book.cover = new_cover
                db.session.commit()
                if new_cover and old_cover: (Path(app.config['UPLOAD_FOLDER']) / old_cover).unlink(missing_ok=True)
                flash('Cập nhật sách thành công.', 'success')
                return redirect(url_for('admin_books'))
            except (ValueError, IntegrityError) as exc:
                db.session.rollback()
                if new_cover: (Path(app.config['UPLOAD_FOLDER']) / new_cover).unlink(missing_ok=True)
                flash(str(exc) if isinstance(exc, ValueError) else 'Lỗi dữ liệu.', 'danger')
    return render_template('admin_book_form.html', form=form, book=book)

@app.post('/admin/books/<int:book_id>/delete')
def admin_book_delete(book_id):
    book = db.get_or_404(Book, book_id)
    if db.session.scalar(select(OrderItem.id).where(OrderItem.book_id == book_id).limit(1)) is not None:
        flash('Sách đã nằm trong đơn hàng nên không thể xoá.', 'danger')
    else:
        filename = book.cover
        db.session.delete(book)
        db.session.commit()
        if filename: (Path(app.config['UPLOAD_FOLDER']) / filename).unlink(missing_ok=True)
        flash('Đã xoá sách.', 'success')
    return redirect(url_for('admin_books'))

@app.get('/admin/categories')
def admin_categories():
    counts = db.session.execute(select(Category, func.count(Book.id).label('n')).outerjoin(Book).group_by(Category.id).order_by(Category.name)).all()
    return render_template('admin_categories.html', rows=counts)

@app.post('/admin/categories/add')
def admin_category_add():
    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()
    if not name or len(name) > 100 or len(description) > 255:
        flash('Tên danh mục bắt buộc, tối đa 100 ký tự; mô tả tối đa 255.', 'danger')
    elif db.session.scalar(select(Category.id).where(func.lower(Category.name) == name.lower())):
        flash('Tên danh mục đã tồn tại.', 'danger')
    else:
        try:
            db.session.add(Category(name=name, description=description))
            db.session.commit()
            flash('Đã thêm danh mục.', 'success')
        except IntegrityError:
            db.session.rollback()
            flash('Danh mục trùng tên.', 'danger')
    return redirect(url_for('admin_categories'))

@app.post('/admin/categories/<int:cat_id>/edit')
def admin_category_edit(cat_id):
    cat = db.get_or_404(Category, cat_id)
    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()
    if not name or len(name) > 100 or len(description) > 255 or db.session.scalar(select(Category.id).where(func.lower(Category.name) == name.lower(), Category.id != cat.id)):
        flash('Tên/mô tả không hợp lệ hoặc tên đã tồn tại.', 'danger')
    else:
        cat.name, cat.description = name, description
        try:
            db.session.commit()
            flash('Cập nhật danh mục thành công.', 'success')
        except IntegrityError:
            db.session.rollback()
            flash('Tên danh mục trùng.', 'danger')
    return redirect(url_for('admin_categories'))

@app.post('/admin/categories/<int:cat_id>/delete')
def admin_category_delete(cat_id):
    cat = db.get_or_404(Category, cat_id)
    count = db.session.scalar(select(func.count(Book.id)).where(Book.category_id == cat_id)) or 0
    if count:
        flash(f'Không thể xoá "{cat.name}": còn {count} sách.', 'danger')
    else:
        db.session.delete(cat)
        db.session.commit()
        flash('Đã xoá danh mục.', 'success')
    return redirect(url_for('admin_categories'))

STATUSES = ['Chờ xác nhận', 'Đang giao', 'Hoàn tất', 'Đã huỷ']
TRANSITIONS = {'Chờ xác nhận': ['Đang giao', 'Đã huỷ'], 'Đang giao': ['Hoàn tất', 'Đã huỷ'], 'Hoàn tất': [], 'Đã huỷ': []}
@app.get('/admin/orders')
def admin_orders():
    status = request.args.get('status', '')
    q = request.args.get('q', '').strip()
    stmt = select(Order).order_by(Order.id.desc())
    if status in STATUSES: stmt = stmt.where(Order.status == status)
    if q:
        conditions = [Order.customer_name.ilike(f'%{q}%'), Order.phone.ilike(f'%{q}%')]
        if q.lstrip('#').isdigit(): conditions.append(Order.id == int(q.lstrip('#')))
        stmt = stmt.where(or_(*conditions))
    pagination = db.paginate(stmt, page=max(1, request.args.get('page', 1, type=int)), per_page=10, error_out=False)
    counts = dict(db.session.execute(select(Order.status, func.count(Order.id)).group_by(Order.status)).all())
    # Tổng của tập lọc, không chỉ trang hiện tại.
    filtered_ids = stmt.with_only_columns(Order.id).order_by(None).subquery()
    filtered_total = db.session.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(Order.id.in_(select(filtered_ids.c.id))))
    return render_template('admin_orders.html', pagination=pagination, counts=counts, statuses=STATUSES, status=status, q=q, filtered_total=filtered_total)

@app.get('/admin/orders/<int:order_id>')
def admin_order_detail(order_id):
    order = db.get_or_404(Order, order_id)
    return render_template('admin_order_detail.html', order=order, transitions=TRANSITIONS[order.status])

@app.post('/admin/orders/<int:order_id>/status')
def admin_order_change(order_id):
    order = db.get_or_404(Order, order_id)
    new_status = request.form.get('status')
    if new_status not in TRANSITIONS[order.status]:
        flash('Không thể chuyển trạng thái này.', 'danger')
    else:
        if new_status == 'Đã huỷ':
            for item in order.items:
                db.session.execute(update(Book).where(Book.id == item.book_id).values(stock=Book.stock + item.quantity))
        order.status = new_status
        db.session.add(OrderHistory(order_id=order.id, status=new_status))
        db.session.commit()
        flash(f'Đã chuyển sang {new_status}.', 'success')
    return redirect(url_for('admin_order_detail', order_id=order_id))

@app.cli.command('seed')
def seed():
    """Tạo 6 sách và danh mục mẫu của Hiệu sách MinKa, không xoá dữ liệu cũ."""
    sample = [
        {
            'category': 'Lập trình ứng dụng',
            'title': 'Học Python qua dự án',
            'author': 'Trần Minh Khoa',
            'price': 135000,
            'stock': 18,
            'publisher': 'NXB Tri Thức Trẻ',
            'year': 2024,
            'cover': 'hoc-python-du-an.png',
            'description': 'Sách hướng dẫn học Python theo các bài toán và dự án thực tế dành cho người mới bắt đầu.'
        },
        {
            'category': 'Phát triển web',
            'title': 'Flask Web từ A đến Z',
            'author': 'Lê Ngọc Anh',
            'price': 149000,
            'stock': 14,
            'publisher': 'NXB Công Nghệ Mới',
            'year': 2025,
            'cover': 'flask-web-a-z.png',
            'description': 'Từng bước xây dựng ứng dụng web với Flask, template, form, session và SQLite.'
        },
        {
            'category': 'Dữ liệu',
            'title': 'SQL thực chiến',
            'author': 'Phạm Đức Long',
            'price': 128000,
            'stock': 9,
            'publisher': 'NXB Dữ Liệu Số',
            'year': 2023,
            'cover': 'sql-thuc-chien.png',
            'description': 'Tổng hợp truy vấn SQL thiết yếu, tối ưu câu lệnh và bài tập ứng dụng cơ sở dữ liệu.'
        },
        {
            'category': 'Công cụ phát triển',
            'title': 'Git & GitHub cho người mới',
            'author': 'Mai Khánh Duy',
            'price': 119000,
            'stock': 22,
            'publisher': 'NXB Lập Trình Việt',
            'year': 2024,
            'cover': 'git-github-moi.png',
            'description': 'Làm quen quản lý phiên bản với Git, làm việc nhóm bằng GitHub và các quy trình commit thực tế.'
        },
        {
            'category': 'Hạ tầng mạng',
            'title': 'Mạng máy tính căn bản',
            'author': 'Vũ Hoàng Nam',
            'price': 142000,
            'stock': 11,
            'publisher': 'NXB Kỹ Thuật Số',
            'year': 2022,
            'cover': 'mang-can-ban.png',
            'description': 'Giải thích kiến thức nền tảng về mô hình OSI, TCP/IP, địa chỉ IP, router, switch và bảo mật cơ bản.'
        },
        {
            'category': 'Kỹ năng lập trình',
            'title': 'Tư duy lập trình sạch',
            'author': 'Đặng Thu Hà',
            'price': 165000,
            'stock': 7,
            'publisher': 'NXB Học Tập Hiện Đại',
            'year': 2025,
            'cover': 'tu-duy-lap-trinh-sach.png',
            'description': 'Rèn luyện thói quen viết mã rõ ràng, dễ bảo trì và tổ chức dự án gọn gàng hơn.'
        },
    ]
    for item in sample:
        cat = db.session.scalar(select(Category).where(Category.name == item['category']))
        if not cat:
            cat = Category(name=item['category'], description=f"Danh mục {item['category']} của Hiệu sách MinKa")
            db.session.add(cat)
            db.session.flush()
        if not db.session.scalar(select(Book.id).where(Book.title == item['title'])):
            db.session.add(Book(
                title=item['title'],
                author=item['author'],
                price=Decimal(item['price']),
                stock=item['stock'],
                category_id=cat.id,
                publisher=item['publisher'],
                publish_year=item['year'],
                cover=item['cover'],
                description=item['description'],
            ))
    db.session.commit()
    print('Đã tạo dữ liệu mẫu của Hiệu sách MinKa (không thêm trùng sách).')

with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True, port=8000)

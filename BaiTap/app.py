from flask import Flask, render_template, request, redirect, url_for, session, flash
from datetime import timedelta
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Length, Regexp, Email, EqualTo, ValidationError

app = Flask(__name__)
app.secret_key = 'chua_khoa_bi_mat_cntt'
app.permanent_session_lifetime = timedelta(days=30)

# Dữ liệu tài khoản (Bài 4 & 5 dùng chung)
USERS = {"admin": "admin123", "an": "an123456"}

# ==========================================
# KHỞI TẠO FORM ĐĂNG KÝ BẰNG FLASK-WTF (BÀI 5)
# ==========================================
class RegistrationForm(FlaskForm):
    username = StringField('Tên đăng nhập', validators=[
        DataRequired(message="Bắt buộc nhập tên đăng nhập."),
        Length(min=4, max=20, message="Tên đăng nhập phải từ 4 đến 20 ký tự."),
        Regexp(r'^[a-z0-9_]+$', message="Chỉ chấp nhận chữ thường không dấu, số và dấu gạch dưới.")
    ])
    
    email = StringField('Email', validators=[
        DataRequired(message="Bắt buộc nhập email."),
        Email(message="Email không đúng định dạng.")
    ])
    
    password = PasswordField('Mật khẩu', validators=[
        DataRequired(message="Bắt buộc nhập mật khẩu."),
        Length(min=8, message="Mật khẩu tối thiểu 8 ký tự.")
    ])
    
    confirm_password = PasswordField('Nhập lại mật khẩu', validators=[
        DataRequired(message="Bắt buộc nhập lại mật khẩu."),
        EqualTo('password', message="Mật khẩu nhập lại không khớp.")
    ])
    
    terms = BooleanField('Đồng ý điều khoản', validators=[
        DataRequired(message="Bạn phải đồng ý với điều khoản.")
    ])

    # Hàm tự động chạy để kiểm tra trùng lặp user
    def validate_username(self, username):
        if username.data in USERS:
            raise ValidationError("Tên đăng nhập đã được sử dụng.")

# ==========================================
# CÁC HÀM HỖ TRỢ BÀI 1, 2, 3
# ==========================================
def parse_number_bai1(val_str):
    if val_str is None or val_str.strip() == "": return None, "Vui lòng nhập một số."
    try: return float(val_str.strip().replace(',', '.')), None
    except ValueError: return None, "Vui lòng nhập một số."

def format_number(val):
    if val is None: return ""
    if isinstance(val, float) and val.is_integer(): return str(int(val))
    return str(val)

def check_score_bai2(val_str):
    if val_str is None or val_str.strip() == "": return None, "Vui lòng nhập một số."
    try:
        num = float(val_str.strip().replace(',', '.'))
        if num < 0 or num > 10: return None, "Điểm phải từ 0 đến 10."
        return num, None
    except ValueError: return None, "Vui lòng nhập một số."

def check_bmi_input(val_str, min_val, max_val, name):
    if val_str is None or val_str.strip() == "": return None, "Vui lòng nhập một số."
    try:
        num = float(val_str.strip().replace(',', '.'))
        if num < min_val or num > max_val: return None, f"Giá trị phải từ {min_val} đến {max_val}."
        return num, None
    except ValueError: return None, "Vui lòng nhập một số."

# ==========================================
# ĐỊNH TUYẾN - ĐĂNG KÝ (BÀI 5) / ĐĂNG NHẬP / ĐĂNG XUẤT
# ==========================================
@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user' in session:
        return redirect(url_for('bai1'))
        
    form = RegistrationForm()
    
    # Nếu form submit (POST) và vượt qua toàn bộ validators
    if form.validate_on_submit():
        USERS[form.username.data] = form.password.data
        flash("Đăng ký thành công! Vui lòng đăng nhập.", "success")
        return redirect(url_for('login'))
            
    return render_template('index.html', active_page='register', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user' in session:
        return redirect(url_for('bai1'))
        
    username = ""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        remember = request.form.get('remember')

        if username in USERS and USERS[username] == password:
            session['user'] = username
            session.permanent = bool(remember)
            flash(f"Đăng nhập thành công. Xin chào {username}!", "success")
            return redirect(url_for('bai1'))
        else:
            flash("Sai tên đăng nhập hoặc mật khẩu.", "error")
            return render_template('index.html', active_page='login', username=username)

    return render_template('index.html', active_page='login')

@app.route('/logout', methods=['POST'])
def logout():
    session.pop('user', None)
    flash("Bạn đã đăng xuất.", "info")
    return redirect(url_for('login'))

@app.route('/profile')
def profile():
    if 'user' not in session:
        flash("Vui lòng đăng nhập để xem trang này.", "error")
        return redirect(url_for('login'))
    return render_template('index.html', active_page='profile')

# ==========================================
# ĐỊNH TUYẾN - CÁC ỨNG DỤNG (CÓ BẢO VỆ)
# ==========================================
@app.route('/bai1', methods=['GET', 'POST'])
def bai1():
    if 'user' not in session:
        flash("Vui lòng đăng nhập để sử dụng Máy tính cơ bản.", "error")
        return redirect(url_for('login'))

    raw_a = raw_b = ""; op = "+"
    error_a = error_b = general_error = result = None
    if request.method == 'POST':
        raw_a = request.form.get('a', '').strip(); raw_b = request.form.get('b', '').strip(); op = request.form.get('op', '').strip()
        if op not in ['+', '-', '*', '/']: general_error = "Phép toán không hợp lệ."
        num_a, err_a = parse_number_bai1(raw_a); num_b, err_b = parse_number_bai1(raw_b)
        if err_a and err_b: error_a = error_b = "Vui lòng nhập một số."
        else: error_a, error_b = err_a, err_b
        if not error_b and op == '/' and num_b == 0: error_b = "Không thể chia cho 0."
        if not error_a and not error_b and not general_error:
            res_val = num_a + num_b if op == '+' else num_a - num_b if op == '-' else num_a * num_b if op == '*' else num_a / num_b
            result = f"{format_number(num_a)} {op} {format_number(num_b)} = {format_number(round(res_val, 4))}"
    return render_template('index.html', active_page='bai1', raw_a=raw_a, raw_b=raw_b, op=op, error_a=error_a, error_b=error_b, general_error=general_error, result=result)

@app.route('/bai2', methods=['GET', 'POST'])
def bai2():
    if 'user' not in session:
        flash("Vui lòng đăng nhập để sử dụng chức năng Tính điểm.", "error")
        return redirect(url_for('login'))

    raw_cc = raw_gk = raw_ck = ""; raw_w_cc = "10"; raw_w_gk = "30"; raw_w_ck = "60"
    error_cc = error_gk = error_ck = error_weight = None
    he_10 = he_4 = diem_chu = trang_thai = None; calculated = False
    if request.method == 'POST':
        raw_cc = request.form.get('cc', '').strip(); raw_gk = request.form.get('gk', '').strip(); raw_ck = request.form.get('ck', '').strip()
        raw_w_cc = request.form.get('weight_cc', '10').strip(); raw_w_gk = request.form.get('weight_gk', '30').strip(); raw_w_ck = request.form.get('weight_ck', '60').strip()
        num_cc, error_cc = check_score_bai2(raw_cc); num_gk, error_gk = check_score_bai2(raw_gk); num_ck, error_ck = check_score_bai2(raw_ck)
        w_cc = w_gk = w_ck = 0
        try:
            w_cc = float(raw_w_cc); w_gk = float(raw_w_gk); w_ck = float(raw_w_ck)
            if w_cc + w_gk + w_ck != 100: error_weight = "Tổng trọng số phải đúng bằng 100%."
        except ValueError: error_weight = "Trọng số phải là dạng số."
        if not error_cc and not error_gk and not error_ck and not error_weight:
            calculated = True
            he_10 = round((num_cc * (w_cc / 100)) + (num_gk * (w_gk / 100)) + (num_ck * (w_ck / 100)), 1)
            if num_ck < 1.0: diem_chu = "F"; he_4 = 0.0
            else:
                if he_10 >= 8.5: diem_chu = "A"; he_4 = 4.0
                elif he_10 >= 7.0: diem_chu = "B"; he_4 = 3.0
                elif he_10 >= 5.5: diem_chu = "C"; he_4 = 2.0
                elif he_10 >= 4.0: diem_chu = "D"; he_4 = 1.0
                else: diem_chu = "F"; he_4 = 0.0
            trang_thai = "Trượt môn" if diem_chu == "F" else "Qua môn"
    return render_template('index.html', active_page='bai2', raw_cc=raw_cc, raw_gk=raw_gk, raw_ck=raw_ck, raw_w_cc=raw_w_cc, raw_w_gk=raw_w_gk, raw_w_ck=raw_w_ck, error_cc=error_cc, error_gk=error_gk, error_ck=error_ck, error_weight=error_weight, calculated=calculated, he_10=he_10, he_4=he_4, diem_chu=diem_chu, trang_thai=trang_thai)

@app.route('/bai3', methods=['GET', 'POST'])
def bai3():
    if 'user' not in session:
        flash("Vui lòng đăng nhập để sử dụng chức năng Tính BMI.", "error")
        return redirect(url_for('login'))

    raw_h = raw_w = ""; error_h = error_w = None
    bmi = phan_loai = mau_sac = can_nang_nen_co = None; calculated = False
    if request.method == 'POST':
        raw_h = request.form.get('height', '').strip(); raw_w = request.form.get('weight', '').strip()
        num_h, error_h = check_bmi_input(raw_h, 50, 250, "Chiều cao"); num_w, error_w = check_bmi_input(raw_w, 10, 300, "Cân nặng")
        if not error_h and not error_w:
            calculated = True
            h_m = num_h / 100
            bmi = round(num_w / (h_m ** 2), 1)
            if bmi < 18.5: phan_loai = "Thiếu cân"; mau_sac = "text-yellow"
            elif bmi < 23.0: phan_loai = "Bình thường"; mau_sac = "text-green"
            elif bmi < 25.0: phan_loai = "Thừa cân"; mau_sac = "text-yellow"
            else: phan_loai = "Béo phì"; mau_sac = "text-red"
            min_w = round(18.5 * (h_m ** 2), 1); max_w = round(22.9 * (h_m ** 2), 1)
            can_nang_nen_co = f"{min_w} - {max_w}"
    return render_template('index.html', active_page='bai3', raw_h=raw_h, raw_w=raw_w, error_h=error_h, error_w=error_w, bmi=bmi, phan_loai=phan_loai, mau_sac=mau_sac, can_nang_nen_co=can_nang_nen_co, calculated=calculated)

if __name__ == '__main__':
    app.run(debug=True)
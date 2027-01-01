from functools import wraps
from flask import request, redirect, render_template, flash, abort, jsonify
from flask_login import login_user, logout_user, current_user
import cloudinary.uploader
from ApartmentApp import app, login, dao, utils
from ApartmentApp.models import RoleEnum


# Chỉ cho đúng vai trò truy cập
def role_required(role):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                if request.path.startswith("/api/"):
                    return jsonify({"err_msg": "Chưa đăng nhập"}), 401
                return redirect("/login")
            if current_user.role != role:
                if request.path.startswith("/api/"):
                    return jsonify({"err_msg": "Không có quyền"}), 403
                abort(403)
            return f(*args, **kwargs)
        return wrapper
    return decorator

quan_ly_required = role_required(RoleEnum.QUANLY)

# Trả thông báo khi có lỗi
@app.errorhandler(ValueError)
def handle_value_error(ex):
    dao.db.session.rollback()
    if request.path.startswith("/api/"):
        return jsonify({"err_msg": str(ex)}), 400
    flash(str(ex), "danger")
    return redirect(request.referrer or "/")

# Flask-Login nạp lại người dùng từ session
@login.user_loader
def load_user(user_id):
    return dao.get_user_by_id(user_id)


# Trang hiển thị chính
@app.route("/")
def index():
    return render_template("index.html", rooms=dao.load_can_ho(request.args.get("q")))


# ========== UC01: Đăng ký ==========
# Xử lý đăng ký
@app.route("/register", methods=['get', 'post'])
def register():
    errors = {}
    if request.method.__eq__("POST"):
        form = request.form
        errors = {k: "Không được bỏ trống" for k in ["name", "cccd", "username", "password", "confirm"]
                  if not form.get(k, "").strip()}
        cccd = form.get("cccd", "")
        if cccd and not (cccd.isdigit() and len(cccd) == 12):
            errors["cccd"] = "CCCD gồm 12 chữ số"
        elif dao.get_user_by_cccd(cccd):
            errors["cccd"] = "CCCD đã tồn tại"
        if dao.get_user_by_username(form.get("username")):
            errors["username"] = "Tên đăng nhập đã tồn tại"
        if form.get("password") != form.get("confirm"):
            errors["confirm"] = "Mật khẩu không khớp!"
        if not errors:
            ava_path = None
            avatar = request.files.get("avatar")
            if avatar:
                ava_path = cloudinary.uploader.upload(avatar)['secure_url']
            dao.add_user(form["name"], form["username"], form["password"], cccd, form.get("phone"), ava_path)
            flash("Đăng ký thành công", "success")
            return redirect('/login')
    return render_template("register.html", errors=errors)


# ========== UC02: Đăng nhập, đăng xuất ==========
# Xử lý đăng nhập
@app.route("/login", methods=['get', 'post'])
def login_my_user():
    if current_user.is_authenticated:
        return redirect("/")
    err_msg = None
    if request.method.__eq__("POST"):
        username = request.form.get("username", "")
        user = dao.auth_user(username, request.form.get("password", ""))
        if user:
            login_user(user)
            return redirect("/")
        err_msg = "Tài khoản hoặc mật khẩu không đúng!" if dao.get_user_by_username(username) \
            else "Tài khoản không tồn tại"
    return render_template("login.html", err_msg=err_msg)

# Đăng xuất
@app.route("/logout")
def logout_my_user():
    logout_user()
    return redirect("/login")


# ========== UC05: Lập hợp đồng ==========
# Trang hợp đồng
@app.route("/hop-dong")
@quan_ly_required
def hop_dong():
    return render_template("hop_dong.html", gia=dao.get_don_gia_hien_hanh(), rooms=dao.load_can_ho_trong(),
                           tenants=dao.load_khach_chua_co_hop_dong(),
                           contracts=dao.load_hop_dong_hieu_luc())

# API lập hợp đồng
@app.route("/api/hop-dong", methods=['post'])
@quan_ly_required
def add_hop_dong_api():
    hd = dao.add_hop_dong(request.get_json())
    return jsonify(utils.to_dict(hd)), 201


# ========== UC06: Thanh lý hợp đồng ==========
# Trang chi tiết thanh lý
@app.route("/hop-dong/<int:id>/thanh-ly")
@quan_ly_required
def thanh_ly(id):
    return render_template("thanh_ly.html", hd=dao.get_hop_dong_hieu_luc(id))

# API thanh lý
@app.route("/api/hop-dong/<int:id>/thanh-ly", methods=['put'])
@quan_ly_required
def thanh_ly_api(id):
    dao.thanh_ly_hop_dong(id, request.get_json())
    return jsonify({"status": 200})


# ========== UC07: Lập hóa đơn ==========
# Trang hóa đơn
@app.route("/hoa-don")
@quan_ly_required
def hoa_don():
    contracts = dao.load_hop_dong_hieu_luc()
    return render_template("hoa_don.html", contracts=contracts, cu={h.id: dao.get_chi_so_cu(h) for h in contracts},
                           bills=dao.load_hoa_don(request.args.get("trang_thai")))

# API xem trước hóa đơn
@app.route("/api/hoa-don/xem-truoc", methods=['post'])
@quan_ly_required
def preview_hoa_don_api():
    return jsonify(dao.tinh_hoa_don(request.get_json()))

# API lưu hóa đơn
@app.route("/api/hoa-don", methods=['post'])
@quan_ly_required
def add_hoa_don_api():
    h = dao.add_hoa_don(request.get_json())
    return jsonify(utils.to_dict(h)), 201


# ========== UC08: Thanh toán ==========
# API thanh toán
@app.route("/api/hoa-don/<int:id>/thanh-toan", methods=['post'])
@quan_ly_required
def thanh_toan_api(id):
    h = dao.add_thanh_toan(id, request.get_json())
    return jsonify({"con_no": h.con_no, "trang_thai": h.trang_thai.name})


# ========== UC10: Thống kê ==========
# Chuẩn bị dữ liệu biểu đồ
@app.route("/thong-ke")
@quan_ly_required
def thong_ke():
    year = request.args.get("nam", type=int)
    thu = {int(t): int(s) for t, s in dao.stats_revenue_by_month(year)}
    rooms = {t.name: n for t, n in dao.count_can_ho_by_trang_thai()}
    chi = {int(t): int(s) for t, s in dao.stats_expense_by_month(year)}
    return render_template("thong_ke.html", chi=[chi.get(m, 0) for m in range(1, 13)], rooms=rooms, sap_het_han=dao.load_sap_het_han(),
                           thu=[thu.get(m, 0) for m in range(1, 13)])


# ========== UC11: Xem hóa đơn ==========
# Khách xem hóa đơn
@app.route("/hoa-don-cua-toi")
@role_required(RoleEnum.KHACHTHUE)
def hoa_don_cua_toi():
    return render_template("hoa_don_cua_toi.html", bills=dao.load_hoa_don_cua_khach(current_user.id))


# ========== Thanh lý: danh sách và lịch sử ==========
# Trang thanh lý
@app.route("/thanh-ly")
@quan_ly_required
def ds_thanh_ly():
    return render_template("ds_thanh_ly.html", contracts=dao.load_hop_dong_hieu_luc(),
                           history=dao.load_hop_dong_da_thanh_ly())


# ========== Gia hạn hợp đồng ==========
# API gia hạn
@app.route("/api/hop-dong/<int:id>/gia-han", methods=['put'])
@quan_ly_required
def gia_han_api(id):
    dao.gia_han_hop_dong(id, request.get_json())
    return jsonify({"status": 200})


# ========== Quản lý tài khoản ==========
# Trang tài khoản
@app.route("/tai-khoan", methods=['get', 'post'])
def tai_khoan():
    if not current_user.is_authenticated:
        return redirect("/login")
    if request.method.__eq__("POST"):
        f = request.form
        dao.change_password(current_user, f.get("old", ""), f.get("new", ""), f.get("confirm", ""))
        flash("Đổi mật khẩu thành công", "success")
        return redirect("/tai-khoan")
    return render_template("tai_khoan.html")


# ========== UC03: Quản lý căn hộ ==========
# Trang danh sách, tìm kiếm căn hộ
@app.route("/can-ho")
@quan_ly_required
def can_ho():
    return render_template("can_ho.html", rooms=dao.load_can_ho(request.args.get("q")))

# API thêm, sửa căn hộ
@app.route("/api/can-ho", methods=['post'])
@app.route("/api/can-ho/<int:id>", methods=['put'])
@quan_ly_required
def save_can_ho_api(id=None):
    dao.save_can_ho(request.get_json(), id)
    return jsonify({"status": 200})

# API xóa căn hộ
@app.route("/api/can-ho/<int:id>", methods=['delete'])
@quan_ly_required
def delete_can_ho_api(id):
    dao.delete_can_ho(id)
    return jsonify({"status": 200})


# ========== UC04: Quản lý khách thuê ==========
# Trang danh sách, tra cứu khách
@app.route("/khach-thue")
@quan_ly_required
def khach_thue():
    return render_template("khach_thue.html", tenants=dao.load_khach_thue(request.args.get("q")))

# API thêm, sửa khách
@app.route("/api/khach-thue", methods=['post'])
@app.route("/api/khach-thue/<int:id>", methods=['put'])
@quan_ly_required
def save_khach_thue_api(id=None):
    dao.save_khach_thue(request.get_json(), id)
    return jsonify({"status": 200})

# API khóa, mở khóa tài khoản
@app.route("/api/khach-thue/<int:id>/khoa", methods=['put'])
@quan_ly_required
def toggle_khach_thue_api(id):
    dao.toggle_khach_thue(id)
    return jsonify({"status": 200})


# ========== UC09: Cấu hình đơn giá ==========
# Trang đơn giá và lịch sử
@app.route("/don-gia")
@quan_ly_required
def don_gia():
    return render_template("don_gia.html", prices=dao.load_don_gia())

# API lưu đơn giá mới
@app.route("/api/don-gia", methods=['post'])
@quan_ly_required
def add_don_gia_api():
    dao.add_don_gia(request.get_json())
    return jsonify({"status": 200}), 201


# ========== API lấy dữ liệu ==========
# API danh sách căn hộ, tìm theo tên
@app.route("/api/can-ho", methods=['get'])
def get_can_ho_api():
    rooms = dao.load_can_ho(request.args.get("q"))
    return jsonify([utils.to_dict(c) for c in rooms])

# API danh sách hóa đơn, lọc theo trạng thái
@app.route("/api/hoa-don", methods=['get'])
@quan_ly_required
def get_hoa_don_api():
    bills = dao.load_hoa_don(request.args.get("trang_thai"))
    return jsonify([utils.to_dict(h) for h in bills])


# Tên hiển thị của các trạng thái
NHAN = {"CON_TRONG": "Đang trống", "CON_HIEU_LUC": "Còn hiệu lực", "DA_THANH_LY": "Đã thanh lý", "DANG_CHO_THUE": "Đang thuê", "CHUA_THANH_TOAN": "Chưa thanh toán",
        "CON_THIEU": "Còn thiếu", "DA_THANH_TOAN": "Đã thanh toán"}
app.add_template_filter(lambda t: NHAN.get(t.name, t.name), "nhan")
app.add_template_filter(lambda n: "{:,}".format(int(n or 0)).replace(",", ".") + " VND", "tien")
app.add_template_filter(lambda d: d.strftime("%d/%m/%Y") if d else "", "ngay")


# Cho mọi trang biết số người tối đa
@app.context_processor
def quy_dinh():
    return {"toi_da": dao.so_nguoi_toi_da()}


# API thêm người ở cùng
@app.route("/api/hop-dong/<int:id>/nguoi", methods=['post'])
@quan_ly_required
def add_nguoi_api(id):
    dao.add_nguoi_o_cung(id, request.get_json())
    return jsonify({"status": 200}), 201


# Trang khoản chi
@app.route("/khoan-chi")
@quan_ly_required
def khoan_chi():
    return render_template("khoan_chi.html", items=dao.load_khoan_chi())


# API thêm khoản chi
@app.route("/api/khoan-chi", methods=['post'])
@quan_ly_required
def add_khoan_chi_api():
    dao.add_khoan_chi(request.get_json())
    return jsonify({"status": 200}), 201


# Khách thuê xem hợp đồng của mình
@app.route("/hop-dong-cua-toi")
@role_required(RoleEnum.KHACHTHUE)
def hop_dong_cua_toi():
    return render_template("hop_dong_cua_toi.html", contracts=dao.load_hop_dong_cua_khach(current_user.id))


if __name__ == "__main__":
    app.run(debug=True, port=5001)

from calendar import monthrange
from datetime import timedelta
import hashlib
from datetime import date
from sqlalchemy import func
from flask_login import current_user
from ApartmentApp import db
from ApartmentApp.models import *
from ApartmentApp import utils


# Băm mật khẩu bằng MD5
def hash_password(password):
    return hashlib.md5(password.encode("utf-8")).hexdigest()


# ========== UC01 + UC02: Đăng ký, đăng nhập ==========
# Tìm tài khoản theo tên đăng nhập
def get_user_by_username(username):
    return NguoiDung.query.filter(NguoiDung.username == username).first()

# Tìm khách theo CCCD
def get_user_by_cccd(cccd):
    return KhachThue.query.filter(KhachThue.cccd == cccd).first()

# Lưu tài khoản khách thuê mới
def add_user(name, username, password, cccd, phone=None, avatar=None):
    u = KhachThue(name=name, username=username, password=hash_password(password),
                  cccd=cccd, phone=phone, avatar=avatar)
    db.session.add(u)
    db.session.commit()

# Kiểm tra thông tin đăng nhập
def auth_user(username, password):
    return NguoiDung.query.filter(NguoiDung.username == username,
                                  NguoiDung.password == hash_password(password),
                                  NguoiDung.active == True).first()

# Lấy tài khoản theo id
def get_user_by_id(user_id):
    return NguoiDung.query.get(user_id)


# ========== UC05: Lập hợp đồng ==========
# Danh sách căn hộ còn trống
def load_can_ho_trong():
    return CanHo.query.filter(CanHo.trang_thai == TrangThaiCanHoEnum.CON_TRONG,
                              CanHo.active == True).all()

# Khách thuê chưa có hợp đồng
def load_khach_chua_co_hop_dong():
    return KhachThue.query.filter(
        KhachThue.active == True,
        ~KhachThue.hop_dongs.any(HopDong.trang_thai == TrangThaiHopDongEnum.CON_HIEU_LUC)).all()

# Kiểm tra và lập hợp đồng, đổi trạng thái căn hộ
def add_hop_dong(data):
    can_ho = CanHo.query.filter(CanHo.id == utils.to_int(data, "can_ho_id", 1)).first()
    khach = KhachThue.query.filter(KhachThue.id == utils.to_int(data, "khach_thue_id", 1)).first()
    if not can_ho or not can_ho.active or can_ho.trang_thai != TrangThaiCanHoEnum.CON_TRONG:
        raise ValueError("Căn hộ không tồn tại hoặc không còn trống")
    if khach not in load_khach_chua_co_hop_dong():
        raise ValueError("Khách thuê không tồn tại hoặc đang có hợp đồng")

    bat_dau = utils.to_date(data, "ngay_bat_dau")
    thoi_han = utils.to_int(data, "thoi_han", 1)
    ket_thuc = tinh_ngay_het_han(bat_dau, thoi_han)
    nguoi = [d.split("-") for d in str(data.get("nguoi_o_cung", "")).splitlines() if d.strip()]
    toi_da = get_don_gia_hien_hanh().so_nguoi_toi_da if get_don_gia_hien_hanh() else 4
    if len(nguoi) + 1 > toi_da:
        raise ValueError(f"Mỗi căn tối đa {toi_da} người thuê")
    hd = HopDong(can_ho=can_ho, khach_thue=khach, quan_ly_id=current_user.id,
                 ngay_bat_dau=bat_dau, ngay_ket_thuc=ket_thuc,
                 tien_coc=utils.to_int(data, "tien_coc"), thoi_han=thoi_han,
                 gia_thue=utils.to_int(data, "gia_thue", 1) if data.get("gia_thue") else can_ho.gia_thue,
                 chi_so_dien_dau=utils.to_int(data, "chi_so_dien_dau"),
                 chi_so_nuoc_dau=utils.to_int(data, "chi_so_nuoc_dau"))
    can_ho.trang_thai = TrangThaiCanHoEnum.DANG_CHO_THUE
    khach.quan_ly_id = current_user.id
    for n in nguoi:
        hd.nguoi_o_cung.append(NguoiOCung(name=n[0].strip(), cccd=n[1].strip() if len(n) > 1 else None))
    db.session.add(hd)
    db.session.commit()
    return hd


# ========== UC06: Thanh lý hợp đồng ==========
# Danh sách hợp đồng còn hiệu lực
def load_hop_dong_hieu_luc():
    return HopDong.query.filter(HopDong.trang_thai == TrangThaiHopDongEnum.CON_HIEU_LUC).all()

# Lấy một hợp đồng còn hiệu lực
def get_hop_dong_hieu_luc(id):
    hd = HopDong.query.filter(HopDong.id == id).first()
    if not hd or hd.trang_thai != TrangThaiHopDongEnum.CON_HIEU_LUC:
        raise ValueError("Hợp đồng không tồn tại hoặc đã thanh lý")
    return hd

# Thanh lý: kiểm tra nợ, ghi bàn giao, trả phòng
def thanh_ly_hop_dong(id, data):
    hd = get_hop_dong_hieu_luc(id)
    no = [h.id for h in hd.hoa_dons if h.trang_thai != TrangThaiHoaDonEnum.DA_THANH_TOAN]
    if no:
        raise ValueError("Còn hóa đơn chưa thanh toán đủ, không thể thanh lý")
    if not isinstance(data.get("hoan_coc"), bool) or not data.get("tinh_trang_ban_giao"):
        raise ValueError("Cần nhập tình trạng phòng khi bàn giao")

    ngay = utils.to_date(data, "ngay_ban_giao")
    if ngay < hd.ngay_bat_dau:
        raise ValueError("Ngày bàn giao không được trước ngày bắt đầu thuê")
    hd.ngay_ban_giao = ngay
    hd.tinh_trang_ban_giao = data["tinh_trang_ban_giao"]
    hd.hoan_coc = data["hoan_coc"]
    hd.noi_that_hu_hong = data.get("noi_that_hu_hong")
    hd.trang_thai = TrangThaiHopDongEnum.DA_THANH_LY
    hd.can_ho.trang_thai = TrangThaiCanHoEnum.CON_TRONG
    db.session.commit()


# ========== UC07: Lập hóa đơn ==========
# Đơn giá mới nhất
def get_don_gia_hien_hanh():
    return CauHinhDonGia.query.order_by(CauHinhDonGia.id.desc()).first()

# Tính tiền hóa đơn (chưa lưu)
def tinh_hoa_don(data):
    """Tính hóa đơn, chưa lưu."""
    hd = get_hop_dong_hieu_luc(utils.to_int(data, "hop_dong_id", 1))
    gia = get_don_gia_hien_hanh()
    if not gia:
        raise ValueError("Chưa cấu hình đơn giá")

    thang, nam = utils.to_int(data, "thang", 1), utils.to_int(data, "nam", 2000)
    if thang > 12:
        raise ValueError("Tháng phải từ 1 đến 12")

    if (nam, thang) < (hd.ngay_bat_dau.year, hd.ngay_bat_dau.month):
        raise ValueError("Kỳ hóa đơn không được trước ngày bắt đầu thuê")
    truoc = HoaDon.query.filter(HoaDon.hop_dong_id == hd.id).order_by(HoaDon.nam.desc(), HoaDon.thang.desc()).first()
    if truoc and (nam, thang) <= (truoc.nam, truoc.thang):
        raise ValueError("Kỳ này phải sau kỳ hóa đơn gần nhất")

    dien_cu = truoc.chi_so_dien_moi if truoc else hd.chi_so_dien_dau
    nuoc_cu = truoc.chi_so_nuoc_moi if truoc else hd.chi_so_nuoc_dau
    dien_moi = utils.to_int(data, "chi_so_dien", dien_cu)
    nuoc_moi = utils.to_int(data, "chi_so_nuoc", nuoc_cu)
    phi = gia.phi_dich_vu + utils.to_int(data, "phi_phat_sinh", default=0)
    tong = hd.gia_thue + (dien_moi - dien_cu) * gia.don_gia_dien \
           + (nuoc_moi - nuoc_cu) * gia.don_gia_nuoc + phi

    return dict(hop_dong_id=hd.id, thang=thang, nam=nam,
                chi_so_dien_cu=dien_cu, chi_so_dien_moi=dien_moi,
                chi_so_nuoc_cu=nuoc_cu, chi_so_nuoc_moi=nuoc_moi,
                don_gia_dien=gia.don_gia_dien, don_gia_nuoc=gia.don_gia_nuoc,
                tien_phong=hd.gia_thue, phi_dich_vu=phi, tong_tien=tong)

# Lưu hóa đơn
def add_hoa_don(data):
    h = HoaDon(quan_ly_id=current_user.id, **tinh_hoa_don(data))
    db.session.add(h)
    db.session.commit()
    return h


# ========== UC08: Thanh toán ==========
# Danh sách hóa đơn, lọc theo trạng thái
def load_hoa_don(trang_thai=None):
    query = HoaDon.query
    if trang_thai:
        if trang_thai not in TrangThaiHoaDonEnum.__members__:
            raise ValueError("Trạng thái không hợp lệ")
        query = query.filter(HoaDon.trang_thai == TrangThaiHoaDonEnum[trang_thai])
    return query.order_by(HoaDon.id.desc()).all()

# Ghi nhận thanh toán, cập nhật trạng thái hóa đơn
def add_thanh_toan(hoa_don_id, data):
    h = HoaDon.query.filter(HoaDon.id == hoa_don_id).first()
    if not h:
        raise ValueError("Hóa đơn không tồn tại")
    so_tien = utils.to_int(data, "so_tien", 1)
    if so_tien > h.con_no:
        raise ValueError(f"Số tiền vượt quá số cần thanh toán ({h.con_no})")
    phuong_thuc = data.get("phuong_thuc")
    if phuong_thuc not in PhuongThucThanhToanEnum.__members__:
        raise ValueError("Chọn phương thức tiền mặt hoặc chuyển khoản")

    h.thanh_toans.append(ThanhToan(so_tien=so_tien, phuong_thuc=PhuongThucThanhToanEnum[phuong_thuc]))
    h.trang_thai = TrangThaiHoaDonEnum.DA_THANH_TOAN if h.con_no == 0 else TrangThaiHoaDonEnum.CON_THIEU
    db.session.commit()
    return h


# ========== UC10: Thống kê ==========
# Tổng tiền thu theo tháng
def stats_revenue_by_month(year=None):
    """Doanh thu thực thu theo tháng."""
    year = year or date.today().year
    thang = func.extract('month', ThanhToan.created_date)
    return db.session.query(thang, func.sum(ThanhToan.so_tien))\
        .filter(func.extract('year', ThanhToan.created_date) == year)\
        .group_by(thang).order_by(thang).all()

# Đếm căn hộ theo trạng thái
def count_can_ho_by_trang_thai():
    return db.session.query(CanHo.trang_thai, func.count(CanHo.id)).group_by(CanHo.trang_thai).all()


# ========== UC11: Khách thuê xem hóa đơn ==========
# Khách xem hoá đơn của mình
def load_hoa_don_cua_khach(khach_id):
    return HoaDon.query.join(HopDong).filter(HopDong.khach_thue_id == khach_id)\
        .order_by(HoaDon.id.desc()).all()


# ========== Trang chủ ==========
# Danh sách và tìm kiếm căn hộ
def load_can_ho(q=None):
    query = CanHo.query.filter(CanHo.active == True)
    if q:
        query = query.filter(CanHo.name.contains(q))
    return query.all()


# ========== Gia hạn hợp đồng ==========
# Gia hạn ngày kết thúc hợp đồng
def gia_han_hop_dong(id, data):
    hd = get_hop_dong_hieu_luc(id)
    hd.thoi_han += utils.to_int(data, "so_thang", 1)
    hd.ngay_ket_thuc = tinh_ngay_het_han(hd.ngay_bat_dau, hd.thoi_han)
    db.session.commit()

def load_hop_dong_da_thanh_ly():
    return HopDong.query.filter(HopDong.trang_thai == TrangThaiHopDongEnum.DA_THANH_LY)\
        .order_by(HopDong.ngay_ban_giao.desc()).all()


# ========== Thống kê thu chi ==========
# ========== Quản lý tài khoản: đổi mật khẩu ==========
# Đổi mật khẩu
def change_password(user, old, new, confirm):
    if user.password != hash_password(old):
        raise ValueError("Mật khẩu cũ không đúng")
    if not new or new != confirm:
        raise ValueError("Mật khẩu mới trống hoặc không khớp")
    user.password = hash_password(new)
    db.session.commit()


# ========== UC03: Quản lý căn hộ ==========
# Thêm mới (id=None) hoặc cập nhật căn hộ
def save_can_ho(data, id=None):
    c = CanHo.query.get(id) if id else CanHo(quan_ly_id=current_user.id)
    name = str(data.get("name", "")).strip()
    if not c or not name:
        raise ValueError("Căn hộ không tồn tại hoặc tên bị bỏ trống")
    if CanHo.query.filter(CanHo.name == name, CanHo.id != id).first():
        raise ValueError("Tên căn hộ đã tồn tại")
    c.name = name
    c.loai_phong = data.get("loai_phong") or "1PN"
    c.dien_tich = utils.to_int(data, "dien_tich", 1)
    c.gia_thue = utils.to_int(data, "gia_thue", 1)
    db.session.add(c)
    db.session.commit()

# Chỉ xóa căn hộ chưa từng có hợp đồng
def delete_can_ho(id):
    c = CanHo.query.get(id)
    if not c or c.hop_dongs:
        raise ValueError("Căn hộ không tồn tại hoặc đã có hợp đồng, không thể xóa")
    db.session.delete(c)
    db.session.commit()


# ========== UC04: Quản lý khách thuê ==========
# Tìm khách theo tên, CCCD hoặc số điện thoại
def load_khach_thue(q=None):
    query = KhachThue.query
    if q:
        query = query.filter(KhachThue.name.contains(q) | KhachThue.cccd.contains(q) | KhachThue.phone.contains(q))
    return query.all()

# Thêm mới hoặc cập nhật hồ sơ khách thuê
def save_khach_thue(data, id=None):
    k = KhachThue.query.get(id) if id else KhachThue(quan_ly_id=current_user.id)
    if not k:
        raise ValueError("Khách thuê không tồn tại")
    name, cccd = str(data.get("name", "")).strip(), str(data.get("cccd", "")).strip()
    if not name or not (cccd.isdigit() and len(cccd) == 12):
        raise ValueError("Cần nhập họ tên và CCCD gồm 12 chữ số")
    if KhachThue.query.filter(KhachThue.cccd == cccd, KhachThue.id != id).first():
        raise ValueError("CCCD đã tồn tại")
    if not id:
        username, password = str(data.get("username", "")).strip(), data.get("password")
        if not username or not password or get_user_by_username(username):
            raise ValueError("Tên đăng nhập trống, đã tồn tại hoặc thiếu mật khẩu")
        k.username, k.password = username, hash_password(password)
    k.name, k.cccd, k.phone = name, cccd, data.get("phone")
    db.session.add(k)
    db.session.commit()

# Khóa hoặc mở khóa tài khoản khách
def toggle_khach_thue(id):
    k = KhachThue.query.get(id)
    if not k:
        raise ValueError("Khách thuê không tồn tại")
    k.active = not k.active
    db.session.commit()


# ========== UC09: Cấu hình đơn giá ==========
# Mỗi lần đổi giá thêm một bản ghi để giữ lịch sử
def add_don_gia(data):
    db.session.add(CauHinhDonGia(don_gia_dien=utils.to_int(data, "don_gia_dien", 1),
                                 don_gia_nuoc=utils.to_int(data, "don_gia_nuoc", 1),
                                 phi_dich_vu=utils.to_int(data, "phi_dich_vu"),
                                 so_nguoi_toi_da=utils.to_int(data, "so_nguoi_toi_da", 1),
                                 quan_ly_id=current_user.id))
    db.session.commit()

# Lịch sử đơn giá, mới nhất đứng đầu
def load_don_gia():
    return CauHinhDonGia.query.order_by(CauHinhDonGia.id.desc()).all()


# Lấy chỉ số điện, nước cũ để hiện khi lập hóa đơn
def get_chi_so_cu(hd):
    if hd.hoa_dons:
        cuoi = max(hd.hoa_dons, key=lambda h: (h.nam, h.thang))
        return cuoi.chi_so_dien_moi, cuoi.chi_so_nuoc_moi
    return hd.chi_so_dien_dau, hd.chi_so_nuoc_dau


# Ngày hết hạn = ngày bắt đầu + số tháng - 1 ngày
def tinh_ngay_het_han(bat_dau, so_thang):
    nam, thang = divmod(bat_dau.month - 1 + so_thang, 12)
    nam, thang = bat_dau.year + nam, thang + 1
    ngay = min(bat_dau.day, monthrange(nam, thang)[1])
    return date(nam, thang, ngay) - timedelta(days=1)


# Hợp đồng hết hạn trong 30 ngày tới (kể cả đã quá hạn)
def load_sap_het_han():
    han = date.today() + timedelta(days=30)
    return [h for h in load_hop_dong_hieu_luc() if h.ngay_ket_thuc <= han]


# Số người tối đa mỗi căn theo quy định hiện hành
def so_nguoi_toi_da():
    gia = get_don_gia_hien_hanh()
    return gia.so_nguoi_toi_da if gia else 4


# Thêm người ở cùng vào hợp đồng đang hiệu lực
def add_nguoi_o_cung(id, data):
    hd = get_hop_dong_hieu_luc(id)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Họ tên không được bỏ trống")
    if hd.can_ho.so_nguoi >= so_nguoi_toi_da():
        raise ValueError(f"Căn {hd.can_ho.name} đã đủ {so_nguoi_toi_da()} người, không thể thêm")
    hd.nguoi_o_cung.append(NguoiOCung(name=name, cccd=data.get("cccd")))
    db.session.commit()


# Thêm khoản chi
def add_khoan_chi(data):
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Nội dung chi không được bỏ trống")
    db.session.add(KhoanChi(name=name, so_tien=utils.to_int(data, "so_tien", 1),
                            ngay_chi=utils.to_date(data, "ngay_chi")))
    db.session.commit()


# Danh sách khoản chi
def load_khoan_chi():
    return KhoanChi.query.order_by(KhoanChi.ngay_chi.desc()).all()


# Tổng chi theo tháng
def stats_expense_by_month(year=None):
    year = year or date.today().year
    thang = func.extract('month', KhoanChi.ngay_chi)
    return db.session.query(thang, func.sum(KhoanChi.so_tien))\
        .filter(func.extract('year', KhoanChi.ngay_chi) == year)\
        .group_by(thang).all()


# Hợp đồng của một khách thuê, mới nhất đứng đầu
def load_hop_dong_cua_khach(khach_id):
    return HopDong.query.filter(HopDong.khach_thue_id == khach_id)\
        .order_by(HopDong.ngay_bat_dau.desc()).all()

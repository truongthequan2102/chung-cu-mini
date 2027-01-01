import json
import hashlib
from datetime import datetime, date
from enum import Enum as UserEnum
from sqlalchemy import Column, Integer, String, Float, ForeignKey, Enum, Boolean, Date, DateTime, UniqueConstraint
from sqlalchemy.orm import relationship
from flask_login import UserMixin
from ApartmentApp import app, db


# Vai trò tài khoản
class RoleEnum(UserEnum):
    KHACHTHUE = 1
    QUANLY = 2

# Trạng thái căn hộ
class TrangThaiCanHoEnum(UserEnum):
    CON_TRONG = 1
    DANG_CHO_THUE = 2

# Trạng thái hợp đồng
class TrangThaiHopDongEnum(UserEnum):
    CON_HIEU_LUC = 1
    DA_THANH_LY = 2

# Trạng thái hóa đơn
class TrangThaiHoaDonEnum(UserEnum):
    CHUA_THANH_TOAN = 1
    CON_THIEU = 2
    DA_THANH_TOAN = 3

# Phương thức thanh toán
class PhuongThucThanhToanEnum(UserEnum):
    TIEN_MAT = 1
    CHUYEN_KHOAN = 2


# Tình trạng thiết bị an ninh
class Base(db.Model):
    __abstract__ = True
    id = Column(Integer, primary_key=True, autoincrement=True)
    active = Column(Boolean, default=True)

    # Tên hiển thị của đối tượng
    def __str__(self):
        return self.name


# Tài khoản chung cho quản lý và khách thuê
class NguoiDung(Base, UserMixin):
    name = Column(String(250), nullable=False)
    username = Column(String(100), nullable=False, unique=True)
    password = Column(String(150), nullable=False)
    phone = Column(String(20))
    avatar = Column(String(300))
    role = Column(Enum(RoleEnum), nullable=False)
    __mapper_args__ = {"polymorphic_on": role}

# Người quản lý (kế thừa NguoiDung)
class QuanLy(NguoiDung):
    id = Column(Integer, ForeignKey(NguoiDung.id), primary_key=True)
    __mapper_args__ = {"polymorphic_identity": RoleEnum.QUANLY}

# Khách thuê (kế thừa NguoiDung)
class KhachThue(NguoiDung):
    id = Column(Integer, ForeignKey(NguoiDung.id), primary_key=True)
    cccd = Column(String(12), nullable=False, unique=True)
    quan_ly_id = Column(Integer, ForeignKey(QuanLy.id))  # trống khi khách tự đăng ký
    hop_dongs = relationship("HopDong", backref="khach_thue", lazy=True,
                             foreign_keys="HopDong.khach_thue_id")
    __mapper_args__ = {"polymorphic_identity": RoleEnum.KHACHTHUE,
                       "inherit_condition": id == NguoiDung.id}


# Căn hộ cho thuê
class CanHo(Base):
    name = Column(String(50), nullable=False, unique=True)
    dien_tich = Column(Float, default=0)
    loai_phong = Column(String(20), default="1PN")
    gia_thue = Column(Integer, nullable=False)
    trang_thai = Column(Enum(TrangThaiCanHoEnum), default=TrangThaiCanHoEnum.CON_TRONG)
    quan_ly_id = Column(Integer, ForeignKey(QuanLy.id))
    hop_dongs = relationship("HopDong", backref="can_ho", lazy=True)

    # Số người đang ở trong căn
    @property
    def so_nguoi(self):
        return sum(1 + len(h.nguoi_o_cung) for h in self.hop_dongs
                   if h.trang_thai == TrangThaiHopDongEnum.CON_HIEU_LUC)

# Đơn giá điện, nước, dịch vụ
class CauHinhDonGia(Base):
    don_gia_dien = Column(Integer, nullable=False)
    don_gia_nuoc = Column(Integer, nullable=False)
    phi_dich_vu = Column(Integer, default=0)
    so_nguoi_toi_da = Column(Integer, default=4)
    created_date = Column(DateTime, default=datetime.now)
    quan_ly_id = Column(Integer, ForeignKey(QuanLy.id))

    # Tên hiển thị của đối tượng
    def __str__(self):
        return f"Điện {self.don_gia_dien} - Nước {self.don_gia_nuoc}"


# Hợp đồng thuê căn hộ
class HopDong(Base):
    can_ho_id = Column(Integer, ForeignKey(CanHo.id), nullable=False)
    khach_thue_id = Column(Integer, ForeignKey(KhachThue.id), nullable=False)
    quan_ly_id = Column(Integer, ForeignKey(QuanLy.id), nullable=False)
    ngay_bat_dau = Column(Date, nullable=False)
    thoi_han = Column(Integer, nullable=False)  # số tháng
    ngay_ket_thuc = Column(Date, nullable=False)
    tien_coc = Column(Integer, default=0)
    gia_thue = Column(Integer, nullable=False)
    chi_so_dien_dau = Column(Integer, default=0)
    chi_so_nuoc_dau = Column(Integer, default=0)
    trang_thai = Column(Enum(TrangThaiHopDongEnum), default=TrangThaiHopDongEnum.CON_HIEU_LUC)
    ngay_ban_giao = Column(Date)
    tinh_trang_ban_giao = Column(String(500))
    hoan_coc = Column(Boolean)
    noi_that_hu_hong = Column(String(500))
    hoa_dons = relationship("HoaDon", backref="hop_dong", lazy=True)


# Người ở cùng với người đứng tên hợp đồng
class NguoiOCung(Base):
    name = Column(String(100), nullable=False)
    cccd = Column(String(12))
    hop_dong_id = Column(Integer, ForeignKey(HopDong.id), nullable=False)
    hop_dong = relationship(HopDong, backref="nguoi_o_cung")


# Hóa đơn theo kỳ
class HoaDon(Base):
    __table_args__ = (UniqueConstraint("hop_dong_id", "thang", "nam"),)
    hop_dong_id = Column(Integer, ForeignKey(HopDong.id), nullable=False)
    quan_ly_id = Column(Integer, ForeignKey(QuanLy.id), nullable=False)
    thang = Column(Integer, nullable=False)
    nam = Column(Integer, nullable=False)
    chi_so_dien_cu = Column(Integer, nullable=False)
    chi_so_dien_moi = Column(Integer, nullable=False)
    chi_so_nuoc_cu = Column(Integer, nullable=False)
    chi_so_nuoc_moi = Column(Integer, nullable=False)
    don_gia_dien = Column(Integer, nullable=False)
    don_gia_nuoc = Column(Integer, nullable=False)
    tien_phong = Column(Integer, nullable=False)
    phi_dich_vu = Column(Integer, default=0)
    tong_tien = Column(Integer, nullable=False)
    trang_thai = Column(Enum(TrangThaiHoaDonEnum), default=TrangThaiHoaDonEnum.CHUA_THANH_TOAN)
    created_date = Column(DateTime, default=datetime.now)
    thanh_toans = relationship("ThanhToan", backref="hoa_don", lazy=True, cascade="all, delete-orphan")

    # Số tiền còn thiếu của hóa đơn
    @property
    def con_no(self):
        return self.tong_tien - sum(t.so_tien for t in self.thanh_toans)


# Mỗi lần khách trả tiền
class ThanhToan(Base):
    hoa_don_id = Column(Integer, ForeignKey(HoaDon.id), nullable=False)
    so_tien = Column(Integer, nullable=False)
    phuong_thuc = Column(Enum(PhuongThucThanhToanEnum), nullable=False)
    created_date = Column(DateTime, default=datetime.now)


# Khoản chi của quản lý
class KhoanChi(Base):
    name = Column(String(250), nullable=False)
    so_tien = Column(Integer, nullable=False)
    ngay_chi = Column(Date, default=date.today, nullable=False)


# Đọc dữ liệu từ file json trong thư mục data rồi thêm vào bảng
def nap_du_lieu(model, ten_file):
    with open(f"ApartmentApp/data/{ten_file}.json", encoding="utf-8") as f:
        for row in json.load(f):
            for key, value in row.items():
                if key.startswith("ngay_") or key == "created_date":
                    row[key] = datetime.strptime(value, "%Y-%m-%d")
            if "password" in row:
                row["password"] = hashlib.md5(row["password"].encode("utf-8")).hexdigest()
            db.session.add(model(**row))
    db.session.commit()


# Tạo bảng và nạp dữ liệu (chỉ nạp khi database chưa có dữ liệu)
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        if not QuanLy.query.first():
            for model, ten_file in [(QuanLy, "quan_ly"), (KhachThue, "khach_thue"), (CanHo, "can_ho"),
                 (CauHinhDonGia, "don_gia"), (HopDong, "hop_dong"), (NguoiOCung, "nguoi_o_cung"), (HoaDon, "hoa_don"),
                 (ThanhToan, "thanh_toan"), (KhoanChi, "khoan_chi")]:
                nap_du_lieu(model, ten_file)
            print("Đã nạp dữ liệu")

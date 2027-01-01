from datetime import date, datetime


# Kiểm tra và đổi dữ liệu nhập sang số nguyên
TEN = {"thoi_han": "Thời hạn", "so_thang": "Số tháng gia hạn", "so_nguoi_toi_da": "Số người tối đa", "can_ho_id": "Căn hộ", "khach_thue_id": "Khách thuê", "tien_coc": "Tiền cọc", "gia_thue": "Giá thuê",
       "chi_so_dien_dau": "Chỉ số điện đầu", "chi_so_nuoc_dau": "Chỉ số nước đầu", "hop_dong_id": "Hợp đồng",
       "thang": "Tháng", "nam": "Năm", "chi_so_dien": "Chỉ số điện mới", "chi_so_nuoc": "Chỉ số nước mới",
       "phi_phat_sinh": "Phí phát sinh", "so_tien": "Số tiền", "dien_tich": "Diện tích", "don_gia_dien": "Giá điện",
       "don_gia_nuoc": "Giá nước", "phi_dich_vu": "Phí dịch vụ", "ngay_bat_dau": "Ngày bắt đầu",
       "ngay_ket_thuc": "Ngày kết thúc", "ngay_ban_giao": "Ngày bàn giao", "ngay_chi": "Ngày chi"}


def to_int(data, key, min_value=0, default=None):
    value = data.get(key, default)
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{TEN.get(key, key)}: bỏ trống hoặc sai định dạng")
    if value < min_value:
        raise ValueError(f"{TEN.get(key, key)}: phải từ {min_value} trở lên")
    return value


# Kiểm tra và đổi chuỗi sang ngày
def to_date(data, key):
    try:
        return datetime.strptime(data.get(key), "%d/%m/%Y").date()
    except (TypeError, ValueError):
        raise ValueError(f"{TEN.get(key, key)}: ngày không hợp lệ (dd/mm/yyyy)")


# Đổi đối tượng thành dict để trả JSON
def to_dict(obj):
    result = {}
    for c in obj.__mapper__.columns:
        if c.key != "password":
            v = getattr(obj, c.key)
            result[c.key] = v.name if hasattr(v, "name") and hasattr(v, "value") else \
                v.isoformat() if hasattr(v, "isoformat") else v
    return result

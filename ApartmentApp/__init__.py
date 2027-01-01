import os
from urllib.parse import quote
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
import cloudinary


# Mật khẩu MySQL trên
DB_PASSWORD = "root"

# Khởi tạo ứng dụng và kết nối MySQL
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "doi-chuoi-bi-mat-nay")
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://root:%s@localhost/apartment_maudb?charset=utf8mb4" % quote(DB_PASSWORD)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = True

# Khởi tạo ORM và quản lý đăng nhập
db = SQLAlchemy(app)
login = LoginManager(app)

# Cấu hình lưu ảnh đại diện (này nhập mã của ông nhe)
cloudinary.config(cloud_name="nhập của ông",
                  api_key="nhập của ông",
                  api_secret="nhập của ông")


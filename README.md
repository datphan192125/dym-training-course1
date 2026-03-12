# 🎓 Training Portal — 7 ngày Onboarding

Hệ thống training nội bộ với cơ chế unlock từng ngày, magic link login, quiz kiểm tra.

---

## 🚀 Cài đặt & Chạy

### 1. Cài dependencies
```bash
cd training_app
pip install -r requirements.txt
```

### 2. Chạy app
```bash
python app.py
```

App chạy tại: **http://localhost:5000**

### 3. Đăng nhập admin lần đầu
- Mặc định admin email: `admin@company.com`
- Đổi bằng biến môi trường: `ADMIN_EMAIL=your@email.com python app.py`
- Vào `http://localhost:5000` → nhập email admin → nhận link ở terminal

---

## 📁 Cấu trúc

```
training_app/
├── app.py              ← Flask routes chính
├── database.py         ← SQLAlchemy models
├── requirements.txt
├── training.db         ← SQLite (tự tạo khi chạy lần đầu)
└── templates/
    ├── index.html          ← Trang login
    ├── magic_sent.html     ← Xác nhận gửi link
    ├── dashboard.html      ← Dashboard 7 ngày
    ├── day.html            ← Nội dung + Quiz
    ├── admin.html          ← Quản lý user
    └── admin_content.html  ← Chỉnh sửa nội dung
```

---

## ✨ Tính năng

### Người dùng
- **Magic link login** — không cần mật khẩu, nhập email → nhận link
- **Dashboard 7 ngày** — thấy tiến độ, ngày nào đã mở, ngày nào chưa
- **Học theo thứ tự** — hoàn thành ngày N mới mở ngày N+1
- **Quiz kiểm tra** — trả lời đúng hết mới hoàn thành ngày

### Admin
- **Whitelist email** — chỉ email được admin thêm mới vào được
- **Quản lý user** — thêm, vô hiệu hóa, cấp/thu quyền admin
- **Unlock thủ công** — mở khóa bất kỳ ngày nào cho bất kỳ user
- **Chỉnh sửa nội dung** — tiêu đề, body HTML, video YouTube, link tài liệu
- **Quản lý quiz** — thêm/xóa câu hỏi cho từng ngày

---

## ⚙️ Cấu hình Production

```bash
# Bắt buộc đổi secret key
export SECRET_KEY="your-secret-key-here"
export ADMIN_EMAIL="admin@yourcompany.com"

# Gửi email thật — chỉnh hàm send_magic_link() trong app.py
# Dùng SMTP, SendGrid, Mailgun, v.v.
```

### Gửi email thật (SMTP):
```python
# Trong app.py, thay hàm send_magic_link():
import smtplib
from email.mime.text import MIMEText

def send_magic_link(email, token):
    link = f"https://yourdomain.com/auth/verify?token={token}"
    msg = MIMEText(f"Click để đăng nhập: {link}")
    msg['Subject'] = 'Link đăng nhập Training Portal'
    msg['From'] = 'no-reply@yourcompany.com'
    msg['To'] = email
    
    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as s:
        s.login('your@gmail.com', 'app-password')
        s.send_message(msg)
    return link
```

---

## 🗺️ Roadmap (có thể thêm sau)

- [ ] Gửi email thật qua SMTP/SendGrid
- [ ] Nâng lên PostgreSQL cho production
- [ ] Export báo cáo tiến độ (CSV)
- [ ] Rich text editor (Quill/TipTap) cho admin
- [ ] Nhiều loại quiz (điền vào chỗ trống, đúng/sai)
- [ ] Thông báo khi hoàn thành

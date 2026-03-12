import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'training.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        is_admin INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS day_progress (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        day_number INTEGER NOT NULL,
        completed INTEGER DEFAULT 0,
        manually_unlocked INTEGER DEFAULT 0,
        completed_at TEXT,
        UNIQUE(user_id, day_number),
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS day_content (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        day_number INTEGER UNIQUE NOT NULL,
        title TEXT DEFAULT '',
        description TEXT DEFAULT '',
        body TEXT DEFAULT '',
        video_url TEXT DEFAULT '',
        links TEXT DEFAULT '',
        updated_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS quiz_questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        day_number INTEGER NOT NULL,
        question_text TEXT NOT NULL,
        option_a TEXT DEFAULT '',
        option_b TEXT DEFAULT '',
        option_c TEXT DEFAULT '',
        option_d TEXT DEFAULT '',
        correct_answer TEXT NOT NULL,
        explanation TEXT DEFAULT '',
        sort_order INTEGER DEFAULT 0
    );
    """)
    conn.commit()

    admin_email = os.environ.get('ADMIN_EMAIL', 'admin@company.com')
    existing = c.execute("SELECT id FROM users WHERE is_admin=1").fetchone()
    if not existing:
        c.execute("INSERT OR IGNORE INTO users (email, is_admin, is_active) VALUES (?, 1, 1)", (admin_email,))
        conn.commit()
        print(f"✅ Admin tạo: {admin_email}")

    for i in range(1, 8):
        ec = c.execute("SELECT id FROM day_content WHERE day_number=?", (i,)).fetchone()
        if not ec:
            c.execute("INSERT INTO day_content (day_number, title, description, body) VALUES (?, ?, ?, ?)",
                      (i, f'Ngày {i}: Chủ đề {i}', f'Mô tả ngắn cho ngày {i}.',
                       f'<p>Nội dung mẫu cho <strong>Ngày {i}</strong>. Vào trang admin để chỉnh sửa.</p>'))
    conn.commit()

    eq = c.execute("SELECT id FROM quiz_questions WHERE day_number=1").fetchone()
    if not eq:
        c.execute("""INSERT INTO quiz_questions (day_number, question_text, option_a, option_b, option_c, option_d, correct_answer, explanation, sort_order)
                     VALUES (1, 'Đây là câu hỏi mẫu. Đáp án nào đúng?', 'Đáp án A', 'Đáp án B (Đúng)', 'Đáp án C', 'Đáp án D', 'B', 'Đáp án B là đúng!', 1)""")
        conn.commit()
        print("✅ Seed quiz xong")
    conn.close()

def get_user_by_email(email):
    conn = get_db()
    u = conn.execute("SELECT * FROM users WHERE email=?", (email.lower(),)).fetchone()
    conn.close(); return u

def get_user_by_id(uid):
    conn = get_db()
    u = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close(); return u

def get_all_users():
    conn = get_db()
    u = conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
    conn.close(); return u

def add_user(email, is_admin=False):
    conn = get_db()
    try:
        conn.execute("INSERT INTO users (email, is_admin, is_active) VALUES (?, ?, 1)", (email.lower(), 1 if is_admin else 0))
        conn.commit(); return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def toggle_user_active(user_id):
    conn = get_db()
    conn.execute("UPDATE users SET is_active = 1 - is_active WHERE id=?", (user_id,))
    conn.commit()
    u = conn.execute("SELECT is_active FROM users WHERE id=?", (user_id,)).fetchone()
    conn.close(); return bool(u['is_active']) if u else False

def toggle_user_admin(user_id):
    conn = get_db()
    conn.execute("UPDATE users SET is_admin = 1 - is_admin WHERE id=?", (user_id,))
    conn.commit()
    u = conn.execute("SELECT is_admin FROM users WHERE id=?", (user_id,)).fetchone()
    conn.close(); return bool(u['is_admin']) if u else False

def get_user_progress(user_id):
    conn = get_db()
    rows = conn.execute("SELECT * FROM day_progress WHERE user_id=?", (user_id,)).fetchall()
    conn.close(); return {r['day_number']: r for r in rows}

def get_all_progress_for_user(user_id):
    conn = get_db()
    rows = conn.execute("SELECT day_number FROM day_progress WHERE user_id=? AND completed=1", (user_id,)).fetchall()
    conn.close(); return [r['day_number'] for r in rows]

def unlock_day_for_user(user_id, day_number):
    conn = get_db()
    conn.execute("""INSERT INTO day_progress (user_id, day_number, manually_unlocked) VALUES (?, ?, 1)
                    ON CONFLICT(user_id, day_number) DO UPDATE SET manually_unlocked=1""", (user_id, day_number))
    conn.commit(); conn.close()

def mark_day_complete(user_id, day_number):
    conn = get_db()
    now = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
    conn.execute("""INSERT INTO day_progress (user_id, day_number, completed, completed_at) VALUES (?, ?, 1, ?)
                    ON CONFLICT(user_id, day_number) DO UPDATE SET completed=1, completed_at=?""",
                 (user_id, day_number, now, now))
    conn.commit(); conn.close()

def get_day_content(day_number):
    conn = get_db()
    r = conn.execute("SELECT * FROM day_content WHERE day_number=?", (day_number,)).fetchone()
    conn.close(); return r

def save_day_content(day_number, title, description, body, video_url, links):
    conn = get_db()
    now = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
    conn.execute("""INSERT INTO day_content (day_number, title, description, body, video_url, links, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(day_number) DO UPDATE SET title=excluded.title, description=excluded.description,
                    body=excluded.body, video_url=excluded.video_url, links=excluded.links, updated_at=excluded.updated_at""",
                 (day_number, title, description, body, video_url, links, now))
    conn.commit(); conn.close()

def get_quiz_questions(day_number):
    conn = get_db()
    rows = conn.execute("SELECT * FROM quiz_questions WHERE day_number=? ORDER BY sort_order", (day_number,)).fetchall()
    conn.close(); return rows

def add_quiz_question(day_number, question_text, option_a, option_b, option_c, option_d, correct_answer, explanation):
    conn = get_db()
    count = conn.execute("SELECT COUNT(*) FROM quiz_questions WHERE day_number=?", (day_number,)).fetchone()[0]
    conn.execute("""INSERT INTO quiz_questions (day_number, question_text, option_a, option_b, option_c, option_d, correct_answer, explanation, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                 (day_number, question_text, option_a, option_b, option_c, option_d, correct_answer, explanation, count + 1))
    conn.commit(); conn.close()

def delete_quiz_question(qid, day_number):
    conn = get_db()
    conn.execute("DELETE FROM quiz_questions WHERE id=? AND day_number=?", (qid, day_number))
    conn.commit(); conn.close()

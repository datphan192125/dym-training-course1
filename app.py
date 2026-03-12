from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from datetime import datetime, timedelta
import secrets
import os
import json
import urllib.request
import urllib.parse
import database as db

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'training-portal-stable-secret-2024-xK9m')
app.permanent_session_lifetime = timedelta(days=7)

GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '')
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '')
GOOGLE_REDIRECT_URI = os.environ.get('GOOGLE_REDIRECT_URI', 'https://dym-training-course1.onrender.com/callback')

GOOGLE_AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
GOOGLE_TOKEN_URL = 'https://oauth2.googleapis.com/token'
GOOGLE_USERINFO_URL = 'https://www.googleapis.com/oauth2/v3/userinfo'

# ---- helpers ----
def is_day_unlocked(day_number, progress):
    if day_number == 1:
        return True
    prev = progress.get(day_number - 1)
    if prev and prev['completed']:
        return True
    curr = progress.get(day_number)
    if curr and curr['manually_unlocked']:
        return True
    return False

def get_current_user():
    if 'user_email' not in session:
        return None
    return db.get_user_by_email(session['user_email'])

# ================================================================
# GOOGLE OAUTH
# ================================================================

@app.route('/')
def index():
    if 'user_email' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/auth/google')
def auth_google():
    state = secrets.token_urlsafe(16)
    session['oauth_state'] = state
    params = urllib.parse.urlencode({
        'client_id': GOOGLE_CLIENT_ID,
        'redirect_uri': GOOGLE_REDIRECT_URI,
        'response_type': 'code',
        'scope': 'openid email profile',
        'state': state,
        'prompt': 'select_account'
    })
    return redirect(f"{GOOGLE_AUTH_URL}?{params}")

@app.route('/auth/google/callback')
def auth_google_callback():
    # Check state — only fail if we had a saved state AND it mismatches
    incoming_state = request.args.get('state')
    saved_state = session.pop('oauth_state', None)
    if saved_state and incoming_state != saved_state:
        flash('Xác thực thất bại. Vui lòng thử lại.', 'error')
        return redirect(url_for('index'))

    error = request.args.get('error')
    if error:
        flash(f'Google từ chối đăng nhập: {error}', 'error')
        return redirect(url_for('index'))

    code = request.args.get('code')
    if not code:
        flash('Không nhận được mã xác thực từ Google.', 'error')
        return redirect(url_for('index'))

    # Exchange code for token
    try:
        token_data = urllib.parse.urlencode({
            'code': code,
            'client_id': GOOGLE_CLIENT_ID,
            'client_secret': GOOGLE_CLIENT_SECRET,
            'redirect_uri': GOOGLE_REDIRECT_URI,
            'grant_type': 'authorization_code'
        }).encode()

        req = urllib.request.Request(GOOGLE_TOKEN_URL, data=token_data,
                                      headers={'Content-Type': 'application/x-www-form-urlencoded'})
        with urllib.request.urlopen(req) as resp:
            token_info = json.loads(resp.read())

        access_token = token_info.get('access_token')
        if not access_token:
            raise Exception('No access token')

        # Get user info
        req2 = urllib.request.Request(GOOGLE_USERINFO_URL,
                                       headers={'Authorization': f'Bearer {access_token}'})
        with urllib.request.urlopen(req2) as resp2:
            user_info = json.loads(resp2.read())

        email = user_info.get('email', '').lower()
        if not email:
            flash('Không lấy được email từ Google.', 'error')
            return redirect(url_for('index'))

        # Check whitelist
        user = db.get_user_by_email(email)
        if not user or not user['is_active']:
            flash(f'Email {email} chưa được cấp quyền truy cập. Liên hệ admin để được thêm vào hệ thống.', 'error')
            return redirect(url_for('index'))

        # Login success
        session.permanent = True
        session['user_email'] = email
        session['user_name'] = user_info.get('name', email)
        session['user_picture'] = user_info.get('picture', '')
        return redirect(url_for('dashboard'))

    except Exception as e:
        print(f"OAuth error: {e}")
        flash('Đã có lỗi xảy ra khi đăng nhập. Vui lòng thử lại.', 'error')
        return redirect(url_for('index'))

@app.route('/auth/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ================================================================
# DASHBOARD
# ================================================================

@app.route('/dashboard')
def dashboard():
    user = get_current_user()
    if not user:
        return redirect(url_for('index'))
    progress = db.get_user_progress(user['id'])
    days_data = []
    for n in range(1, 8):
        content = db.get_day_content(n)
        prog = progress.get(n)
        unlocked = is_day_unlocked(n, progress)
        completed_at = None
        if prog and prog['completed_at']:
            try:
                completed_at = datetime.strptime(prog['completed_at'], '%Y-%m-%d %H:%M:%S')
            except:
                pass
        days_data.append({
            'number': n,
            'title': content['title'] if content else f'Ngày {n}',
            'description': content['description'] if content else '',
            'unlocked': unlocked,
            'completed': bool(prog['completed']) if prog else False,
            'completed_at': completed_at,
        })
    return render_template('dashboard.html', user=user, days=days_data,
                           is_admin=bool(user['is_admin']),
                           user_name=session.get('user_name', user['email']),
                           user_picture=session.get('user_picture', ''))

# ================================================================
# DAY VIEW
# ================================================================

@app.route('/day/<int:day_number>')
def day_view(day_number):
    user = get_current_user()
    if not user:
        return redirect(url_for('index'))
    if day_number < 1 or day_number > 7:
        return redirect(url_for('dashboard'))
    progress = db.get_user_progress(user['id'])
    if not is_day_unlocked(day_number, progress):
        flash('Ngày này chưa được mở khóa.', 'error')
        return redirect(url_for('dashboard'))
    content = db.get_day_content(day_number)
    questions = db.get_quiz_questions(day_number)
    prog = progress.get(day_number)
    return render_template('day.html', user=user, day_number=day_number,
                           content=content, questions=questions,
                           progress=prog, is_admin=bool(user['is_admin']))

@app.route('/day/<int:day_number>/complete', methods=['POST'])
def complete_day(day_number):
    user = get_current_user()
    if not user:
        return jsonify({'success': False}), 401
    data = request.get_json()
    answers = data.get('answers', {})
    questions = db.get_quiz_questions(day_number)
    all_correct = True
    results = {}
    for q in questions:
        user_answer = answers.get(str(q['id']))
        correct = (user_answer == q['correct_answer'])
        results[str(q['id'])] = {
            'correct': correct,
            'correct_answer': q['correct_answer'],
            'explanation': q['explanation']
        }
        if not correct:
            all_correct = False
    if all_correct or not questions:
        db.mark_day_complete(user['id'], day_number)
    return jsonify({'success': True, 'all_correct': all_correct, 'results': results})

# ================================================================
# ADMIN
# ================================================================

@app.route('/admin')
def admin():
    user = get_current_user()
    if not user or not user['is_admin']:
        flash('Bạn không có quyền truy cập.', 'error')
        return redirect(url_for('dashboard'))
    all_users = db.get_all_users()
    users_data = []
    for u in all_users:
        completed = db.get_all_progress_for_user(u['id'])
        users_data.append({
            'id': u['id'], 'email': u['email'],
            'is_admin': bool(u['is_admin']), 'is_active': bool(u['is_active']),
            'created_at': u['created_at'], 'completed_days': completed,
        })
    return render_template('admin.html', users=users_data, current_user=user)

@app.route('/admin/user/add', methods=['POST'])
def admin_add_user():
    user = get_current_user()
    if not user or not user['is_admin']:
        return redirect(url_for('index'))
    email = request.form.get('email', '').strip().lower()
    is_admin = request.form.get('is_admin') == 'on'
    if not email:
        flash('Email không hợp lệ.', 'error')
        return redirect(url_for('admin'))
    if db.add_user(email, is_admin):
        flash(f'Đã thêm {email}.', 'success')
    else:
        flash(f'{email} đã tồn tại.', 'error')
    return redirect(url_for('admin'))

@app.route('/admin/user/<int:user_id>/toggle-active', methods=['POST'])
def admin_toggle_active(user_id):
    user = get_current_user()
    if not user or not user['is_admin']:
        return jsonify({'success': False}), 403
    new_val = db.toggle_user_active(user_id)
    return jsonify({'success': True, 'is_active': new_val})

@app.route('/admin/user/<int:user_id>/toggle-admin', methods=['POST'])
def admin_toggle_admin(user_id):
    user = get_current_user()
    if not user or not user['is_admin']:
        return jsonify({'success': False}), 403
    new_val = db.toggle_user_admin(user_id)
    return jsonify({'success': True, 'is_admin': new_val})

@app.route('/admin/user/<int:user_id>/unlock-day', methods=['POST'])
def admin_unlock_day(user_id):
    user = get_current_user()
    if not user or not user['is_admin']:
        return jsonify({'success': False}), 403
    data = request.get_json()
    db.unlock_day_for_user(user_id, data.get('day'))
    return jsonify({'success': True})

@app.route('/admin/content/<int:day_number>', methods=['GET', 'POST'])
def admin_content(day_number):
    user = get_current_user()
    if not user or not user['is_admin']:
        return redirect(url_for('dashboard'))
    content = db.get_day_content(day_number)
    questions = db.get_quiz_questions(day_number)
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'save_content':
            db.save_day_content(day_number,
                request.form.get('title', ''), request.form.get('description', ''),
                request.form.get('body', ''), request.form.get('video_url', ''),
                request.form.get('links', ''))
            flash('Đã lưu nội dung.', 'success')
        elif action == 'add_question':
            db.add_quiz_question(day_number,
                request.form.get('question_text', ''),
                request.form.get('option_a', ''), request.form.get('option_b', ''),
                request.form.get('option_c', ''), request.form.get('option_d', ''),
                request.form.get('correct_answer', 'A'), request.form.get('explanation', ''))
            flash('Đã thêm câu hỏi.', 'success')
        elif action == 'delete_question':
            db.delete_quiz_question(request.form.get('question_id'), day_number)
            flash('Đã xóa câu hỏi.', 'success')
        return redirect(url_for('admin_content', day_number=day_number))
    return render_template('admin_content.html', day_number=day_number,
                           content=content, questions=questions, admin_user=user)

# ================================================================
if __name__ == '__main__':
    db.init_db()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))

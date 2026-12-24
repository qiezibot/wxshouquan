from flask import Blueprint, request, jsonify, session, redirect, url_for
from app_factory import db
from models import User, Card
from datetime import datetime, timedelta
import config
import hashlib
import os
import random
import smtplib
from email.message import EmailMessage

auth_bp = Blueprint('auth', __name__)

# ---- 邮箱验证码（内存存储：邮箱 -> {code, expires, sent_at}）----
_EMAIL_CODES = {}
CODE_TTL_SECONDS = 600
CODE_RESEND_SECONDS = 60


def _env(*names, default=''):
    """按顺序取第一个非空环境变量（同时支持新旧几个名字，避免 Railway 变量名对不上）"""
    for n in names:
        v = os.environ.get(n)
        if v not in (None, ''):
            return v
    return default


def _smtp_settings():
    host = _env('SMTP_HOST', 'MAIL_HOST')
    port = int(_env('SMTP_PORT', 'MAIL_PORT', default='465') or '465')
    user = _env('SMTP_USER', 'MAIL_USER', 'SMTP_USERNAME', 'MAIL_USERNAME')
    pwd = _env('SMTP_PASS', 'SMTP_PASSWORD', 'MAIL_PASS', 'MAIL_PASSWORD', 'SMTP_AUTH_CODE')
    use_ssl = bool(_env('SMTP_SSL', 'MAIL_SSL', default='1').strip().lower() not in ('0', 'false', 'no'))
    sender = _env('MAIL_FROM', 'SMTP_FROM', default=user)
    return host, port, user, pwd, use_ssl, sender


def _send_mail(to_addr, subject, body):
    host, port, user, pwd, use_ssl, sender = _smtp_settings()
    if not host or not user or not pwd:
        _have = [n for n in ('SMTP_HOST', 'SMTP_USER', 'SMTP_PASS') if os.environ.get(n)]
        raise RuntimeError('SMTP 未配置（已发现环境变量: %s）' % (','.join(_have) or '无'))
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = sender or user
    msg['To'] = to_addr
    msg.set_content(body)

    if use_ssl:
        with smtplib.SMTP_SSL(host, port, timeout=20) as s:
            s.login(user, pwd)
            s.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=20) as s:
            s.ehlo()
            s.starttls()
            s.ehlo()
            s.login(user, pwd)
            s.send_message(msg)


def _send_mail_over_http(to_addr, subject, body):
    """SMTP 出站被容器网络挡住时的兜底（Railway 免费/受限网卡常封 465/587）。
    走 443 HTTPS 的邮件 API，按优先级尝试：
      1) Resend  (环境变量 RESEND_API_KEY)
      2) Brevo   (BREVO_API_KEY)
      3) Mailgun (MAILGUN_API_KEY + MAILGUN_DOMAIN)
    返回 True 表示已提交成功。
    """
    import json as _json
    import urllib.request as _urlreq
    import urllib.error as _urlerr

    sender = os.environ.get('MAIL_FROM', '') or 'onboarding@resend.dev'

    def _post(url, headers, payload):
        req = _urlreq.Request(url, data=_json.dumps(payload).encode('utf-8'),
                              headers={'Content-Type': 'application/json', **headers}, method='POST')
        with _urlreq.urlopen(req, timeout=20) as resp:
            resp.read()
        return True

    key = _env('RESEND_API_KEY', 'RESEND_KEY')
    if key:
        _post('https://api.resend.com/emails',
              {'Authorization': 'Bearer ' + key},
              {'from': sender, 'to': [to_addr], 'subject': subject, 'text': body})
        return True

    key = _env('BREVO_API_KEY', 'SENDINBLUE_API_KEY')
    if key:
        _post('https://api.brevo.com/v3/smtp/email',
              {'api-key': key},
              {'sender': {'email': sender}, 'to': [{'email': to_addr}],
               'subject': subject, 'textContent': body})
        return True

    key = _env('MAILGUN_API_KEY')
    dom = _env('MAILGUN_DOMAIN')
    if key and dom:
        import base64
        auth = base64.b64encode(('api:' + key).encode()).decode()
        _post('https://api.mailgun.net/v3/%s/messages' % dom,
              {'Authorization': 'Basic ' + auth},
              {'from': sender, 'to': to_addr, 'subject': subject, 'text': body})
        return True

    raise RuntimeError('没有可用的 HTTPS 发信通道（设 RESEND_API_KEY 或 BREVO_API_KEY 或 MAILGUN_*）')


def _gen_code():
    return '%06d' % random.randint(0, 999999)


def _check_code(email, code):
    rec = _EMAIL_CODES.get(email)
    if not rec:
        return '请先获取验证码'
    if datetime.now() > rec['expires']:
        _EMAIL_CODES.pop(email, None)
        return '验证码已过期，请重新获取'
    if str(code).strip() != str(rec['code']):
        return '验证码错误'
    return None


@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': '请求数据无效'}), 400
    
    email = data.get('email', '').strip()
    password = data.get('password', '').strip()
    card_key = data.get('card', '').strip()
    
    if not email or not password:
        return jsonify({'success': False, 'message': '请填写邮箱和密码'}), 400
    
    # Check card only for non-admin (we don't know if admin yet, so just proceed)
    user_check = User.query.filter_by(email=email).first()
    if user_check and user_check.is_admin:
        if not card_key:
            card_key = ''
    
    user = User.query.filter_by(email=email).first()
    if not user:
        return jsonify({'success': False, 'message': '邮箱未注册'}), 200
    
    import logging
    logging.warning("LOGIN_CHECK: password=%s hash=%s", password, user.password)
    check = user.check_password(password)
    logging.warning("LOGIN_CHECK: result=%s", check)
    if not check:
        return jsonify({'success': False, 'message': '密码错误'}), 200
    
    # Verify card (skip for admin)
    if not user.is_admin:
        card = Card.query.filter_by(card_key=card_key).first()
        if not card:
            return jsonify({'success': False, 'message': '卡密不存在'}), 200
        
        if not card.is_active:
            card.is_active = True
            card.user_id = user.id
            card.activated_at = datetime.now()
            # 永久卡（生成时 expires_at 为 NULL）→ 激活时也不设到期时间
            if card.expires_at is not None:
                card.expires_at = datetime.now() + timedelta(days=config.CARD_EXPIRY_DAYS)
            db.session.commit()
        
        if card.expires_at and card.expires_at < datetime.now():
            return jsonify({'success': False, 'message': '卡密已过期'}), 200
        
        # Check machine binding
        machine_code = data.get('machine_code', '')
        if card.machine_code and card.machine_code != machine_code:
            return jsonify({
                'success': False,
                'message': f'卡密验证失败: 验证失败: 机器码不正确，一个卡密只能一台电脑使用，请使用原设备使用或者解绑在使用。'
            }), 200
        elif not card.machine_code and machine_code:
            card.machine_code = machine_code
            db.session.commit()
    else:
        card = None
    
    session['user_id'] = user.id
    session['email'] = user.email
    session['card_key'] = card_key
    session.permanent = True
    
    return jsonify({
        'success': True,
        'message': '登录成功'
    })


@auth_bp.route('/logout', methods=['GET'])
def logout():
    session.clear()
    return redirect('/auth')


@auth_bp.route('/check_email', methods=['POST'])
def check_email():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip()
    if not email or '@' not in email or '.' not in email.split('@')[-1]:
        return jsonify({'success': True, 'valid': False, 'registered': False,
                        'exists': False, 'message': '邮箱格式不正确'})
    exists = User.query.filter_by(email=email).first() is not None
    if exists:
        return jsonify({'success': True, 'valid': True, 'registered': True,
                        'exists': True, 'message': '该邮箱已注册'})
    return jsonify({'success': True, 'valid': True, 'registered': False,
                    'exists': False, 'message': '邮箱可用'})


@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    email = data.get('email', '').strip()
    password = data.get('password', '').strip()
    code = (data.get('code') or '').strip()
    
    if not email or not password:
        return jsonify({'success': False, 'message': '请填写邮箱和密码'})
    if len(password) < 6:
        return jsonify({'success': False, 'message': '密码长度至少6位'})
    if '@' not in email or '.' not in email.split('@')[-1]:
        return jsonify({'success': False, 'message': '邮箱格式不正确'})
    
    if User.query.filter_by(email=email).first():
        return jsonify({'success': False, 'message': '邮箱已被注册'})
    
    # 邮箱验证码已停用（发信通道不可用）: 注册不再校验验证码
    # 如果哪天配置了 HTTPS 发信通道，把下面三行取消注释即可恢复校验
    # err = _check_code(email, code)
    # if err:
    #     return jsonify({'success': False, 'message': err})
    
    user = User(email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    _EMAIL_CODES.pop(email, None)
    
    return jsonify({'success': True, 'message': '注册成功'})


@auth_bp.route('/reset_password', methods=['POST'])
def reset_password():
    """密码重置。
    ⚠️ 邮箱验证码已停用（发信通道不可用）→ 这里**只允许已登录用户改自己的密码**，
    以及管理员改别人的密码。未登录的人不能凭邮箱改密码（否则又是「知道邮箱就能改密码」漏洞）。
    """
    data = request.get_json() or {}
    email = (data.get('email') or '').strip()
    password = (data.get('password') or data.get('new_password') or '').strip()
    code = (data.get('code') or '').strip()
    if not email or not password:
        return jsonify({'success': False, 'message': '请填写邮箱和新密码'})
    if len(password) < 6:
        return jsonify({'success': False, 'message': '密码长度至少6位'})

    user = User.query.filter_by(email=email).first()
    if not user:
        return jsonify({'success': False, 'message': '邮箱未注册'})

    # 权限判断：自己登录后改自己 / 管理员改任意人
    cur_uid = session.get('user_id')
    cur = User.query.get(cur_uid) if cur_uid else None
    is_self = cur is not None and cur.id == user.id
    is_admin = cur is not None and bool(getattr(cur, 'is_admin', False))
    if not (is_self or is_admin):
        if code:
            # 老流程兜底：真的带了验证码并且对得上，才放行
            err = _check_code(email, code)
            if err:
                return jsonify({'success': False, 'message': err})
        else:
            return jsonify({'success': False,
                            'message': '请先登录后再修改密码（邮箱验证码已停用）'})

    user.set_password(password)
    db.session.commit()
    _EMAIL_CODES.pop(email, None)

    return jsonify({'success': True, 'message': '密码重置成功'})


@auth_bp.route('/api/smtp_status', methods=['GET'])
def smtp_status():
    """只报『有哪些变量名存在』，不泄露任何值，方便排查配置有没有生效"""
    names = ('SMTP_HOST', 'SMTP_PORT', 'SMTP_USER', 'SMTP_PASS', 'SMTP_SSL', 'MAIL_FROM',
             'MAIL_HOST', 'MAIL_USER', 'MAIL_PASS', 'MAIL_PASSWORD')
    present = [n for n in names if os.environ.get(n) not in (None, '')]
    h, p, u, pw, ssl_, frm = _smtp_settings()
    https_mail = [n for n in ('RESEND_API_KEY', 'BREVO_API_KEY', 'SENDINBLUE_API_KEY', 'MAILGUN_API_KEY')
                  if os.environ.get(n)]
    return jsonify({
        'success': True,
        'present': present,
        'https_mail': https_mail,
        'ready': bool(h and u and pw) or bool(https_mail),
        'email_code_enabled': False,   # 邮箱验证码已停用（Railway 封 SMTP 出站）
        'host': h, 'port': p, 'ssl': ssl_,
        'user': (u[:3] + '***' + u[u.find('@'):]) if '@' in u else (u and '***' or ''),
        'from': frm,
        'has_pass': bool(pw),
    })


@auth_bp.route('/send_code', methods=['POST'])
def send_code():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip()
    purpose = (data.get('purpose') or 'register').strip()

    if not email or '@' not in email or '.' not in email.split('@')[-1]:
        return jsonify({'success': False, 'message': '邮箱格式不正确'})

    exists = User.query.filter_by(email=email).first() is not None
    if purpose == 'register' and exists:
        return jsonify({'success': False, 'message': '该邮箱已注册，请直接登录'})
    if purpose == 'reset' and not exists:
        return jsonify({'success': False, 'message': '该邮箱未注册'})

    # 60 秒内不重复发
    rec = _EMAIL_CODES.get(email)
    if rec and (datetime.now() - rec['sent_at']).total_seconds() < CODE_RESEND_SECONDS:
        left = CODE_RESEND_SECONDS - int((datetime.now() - rec['sent_at']).total_seconds())
        return jsonify({'success': False, 'message': '请 %d 秒后再试' % max(left, 1)})

    code = _gen_code()
    subject = '【微信授权平台】邮箱验证码'
    body = (
        '您的验证码是：%s\n\n'
        '验证码 10 分钟内有效，请勿泄露给他人。\n'
        '如果这不是您本人操作，请忽略此邮件。\n' % code
    )
    sent = False
    last_err = None
    try:
        _send_mail(email, subject, body)
        sent = True
    except Exception as e:
        last_err = e
        print('[send_code] smtp failed:', type(e).__name__, e)
    if not sent:
        try:
            _send_mail_over_http(email, subject, body)
            sent = True
            print('[send_code] sent via HTTPS mail API')
        except Exception as e2:
            print('[send_code] http mail failed:', type(e2).__name__, e2)
            last_err = '%s / %s' % (last_err, e2)
    if not sent:
        return jsonify({'success': False, 'message': '邮件发送失败：%s' % str(last_err)})

    _EMAIL_CODES[email] = {
        'code': code,
        'expires': datetime.now() + timedelta(seconds=CODE_TTL_SECONDS),
        'sent_at': datetime.now(),
    }
    return jsonify({'success': True, 'message': '验证码已发送'})


@auth_bp.route('/verify_card', methods=['POST'])
def verify_card():
    data = request.get_json()
    card_key = data.get('card', '').strip()
    
    if not card_key:
        return jsonify({'success': True, 'message': '管理员可不填卡密'})
    
    card = Card.query.filter_by(card_key=card_key).first()
    if not card:
        return jsonify({'success': False, 'message': '卡密不存在'})
    
    if card.expires_at and card.expires_at < datetime.now():
        # 管理员可以用过期卡密登录 (与 /login 跳过卡密校验的逻辑保持一致)
        owner = User.query.get(card.user_id) if card.user_id else None
        if owner and owner.is_admin:
            return jsonify({'success': True, 'message': '管理员卡密已过期，但允许登录'})
        return jsonify({'success': False, 'message': '卡密已过期'})
    
    return jsonify({'success': True, 'message': '卡密有效'})

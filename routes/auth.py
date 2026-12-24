from flask import Blueprint, request, jsonify, session, redirect, url_for
from app_factory import db
from models import User, Card
from datetime import datetime, timedelta
import config
import hashlib

auth_bp = Blueprint('auth', __name__)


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
    
    if not email or not password:
        return jsonify({'success': False, 'message': '请填写邮箱和密码'})
    
    if User.query.filter_by(email=email).first():
        return jsonify({'success': False, 'message': '邮箱已被注册'})
    
    user = User(email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    
    return jsonify({'success': True, 'message': '注册成功'})


@auth_bp.route('/reset_password', methods=['POST'])
def reset_password():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip()
    password = (data.get('password') or data.get('new_password') or '').strip()
    if not email or not password:
        return jsonify({'success': False, 'message': '请填写邮箱和新密码'})
    if len(password) < 6:
        return jsonify({'success': False, 'message': '密码长度至少6位'})

    user = User.query.filter_by(email=email).first()
    if not user:
        return jsonify({'success': False, 'message': '邮箱未注册'})

    user.set_password(password)
    db.session.commit()

    return jsonify({'success': True, 'message': '密码重置成功'})


@auth_bp.route('/send_code', methods=['POST'])
def send_code():
    # Simplified: just return success (would need email service in production)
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

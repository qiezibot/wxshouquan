from flask import Blueprint, request, jsonify, session, make_response
from app_factory import db
from models import Card, AuthCode, PrivateGame, PublicGame, GameSubmit, Inventory, AuthSession, User
from datetime import datetime
import uuid
import json as json_module
import qrcode
from io import BytesIO

api_bp = Blueprint('api', __name__)


def login_required():
    if 'user_id' not in session:
        return None
    return session['user_id']



@api_bp.route('/users', methods=['GET'])
def get_users():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    from models import User, Card
    users = User.query.order_by(User.id.desc()).all()
    result = []
    for u in users:
        card = Card.query.filter_by(user_id=u.id).order_by(Card.id.desc()).first()
        result.append({
            'id': u.id,
            'email': u.email,
            'is_admin': u.is_admin,
            'created_at': u.created_at.strftime('%Y-%m-%d %H:%M:%S') if u.created_at else '',
            'card_key': card.card_key if card else '',
            'card_active': card.is_active if card else False
        })
    return jsonify({'success': True, 'data': result})

@api_bp.route('/card_status', methods=['GET'])
def card_status():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    
    card_key = session.get('card_key', '')
    card = Card.query.filter_by(card_key=card_key).first() if card_key else None
    if not card:
        # 兜底: 管理员登录时没带卡密，取名下最新一张
        card = Card.query.filter_by(user_id=user_id).order_by(Card.id.desc()).first()
    
    if not card:
        return jsonify({'success': False, 'result': '\u5361\u5bc6\u4e0d\u5b58\u5728'})
    
    if card.expires_at and card.expires_at < datetime.now():
        return jsonify({'success': False, 'result': '\u5361\u5bc6\u5df2\u5230\u671f'})
    
    if card.expires_at:
        result = f"卡密：{card.card_key} 验证成功。到期时间：{card.expires_at.strftime('%Y-%m-%d %H:%M:%S.%f')}"
    else:
        result = f"卡密：{card.card_key} 验证成功。永久有效（不激活不过期）"
    return jsonify({'success': True, 'result': result})


@api_bp.route('/verify_card_validity', methods=['POST'])
def verify_card_validity():
    data = request.get_json()
    card_key = data.get('card', '')
    
    card = Card.query.filter_by(card_key=card_key).first()
    if not card:
        return jsonify({'success': False, 'message': '\u5361\u5bc6\u4e0d\u5b58\u5728'})
    
    # expires_at 为 NULL → 永久有效（不激活不过期）
    valid = (card.expires_at is None) or (card.expires_at > datetime.now())
    return jsonify({'success': True, 'valid': valid})




@api_bp.route('/qrcode/<path:code>')
def generate_qrcode(code):
    from flask import send_file
    try:
        img = qrcode.make(code)
        buf = BytesIO()
        img.save(buf, format='PNG')
        buf.seek(0)
        return send_file(buf, mimetype='image/png')
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@api_bp.route('/auth_codes/batch_disable', methods=['POST'])
def batch_disable_auth_codes():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    from models import AuthCode
    data = request.get_json()
    ids = data.get('ids', [])
    for acid in ids:
        ac = AuthCode.query.get(acid)
        if ac:
            ac.status = 'disabled'
    db.session.commit()
    return jsonify({'success': True, 'message': '已停用 ' + str(len(ids)) + ' 个对接码'})

@api_bp.route('/auth_codes/batch_delete', methods=['POST'])
def batch_del_auth_codes_new():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    from models import AuthCode, Inventory
    data = request.get_json()
    ids = data.get('ids', [])
    if not ids:
        return jsonify({'success': False, 'message': '请提供ID列表'})
    count = 0
    for acid in ids:
        ac = AuthCode.query.get(acid)
        if ac:
            Inventory.query.filter_by(auth_code=ac.auth_code).delete()
            db.session.delete(ac)
            count += 1
    db.session.commit()
    return jsonify({'success': True, 'message': '已删除 ' + str(count) + ' 个对接码及关联库存'})

@api_bp.route('/auth_codes/batch_enable', methods=['POST'])
def batch_enable_auth_codes():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    from models import AuthCode
    data = request.get_json()
    ids = data.get('ids', [])
    for acid in ids:
        ac = AuthCode.query.get(acid)
        if ac:
            ac.status = 'active'
    db.session.commit()
    return jsonify({'success': True, 'message': '已启用 ' + str(len(ids)) + ' 个对接码'})

@api_bp.route('/auth_codes/<int:code_id>/delete', methods=['POST'])
def single_delete_auth_code(code_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    from models import AuthCode, Inventory
    ac = AuthCode.query.get(code_id)
    if not ac:
        return jsonify({'success': False, 'message': '对接码不存在'})
    Inventory.query.filter_by(auth_code=ac.auth_code).delete()
    db.session.delete(ac)
    db.session.commit()
    return jsonify({'success': True, 'message': '已删除'})

@api_bp.route('/auth_codes', methods=['GET', 'POST'])
def get_auth_codes():
    if request.method == 'POST':
        user_id = login_required()
        if not user_id:
            return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '\u8bf7\u63d0\u4f9b\u53c2\u6570'})
        import random, string
        code = (data.get('auth_code') or '').strip()
        if code:
            # 用户自定义对接码：只允许字母/数字/下划线/短横线，4-64 位
            import re
            if not re.match(r'^[A-Za-z0-9_-]{4,64}$', code):
                return jsonify({'success': False, 'message': '\u5bf9\u63a5\u7801\u53ea\u80fd\u662f\u5b57\u6bcd/\u6570\u5b57/\u4e0b\u5212\u7ebf/\u77ed\u6a2a\u7ebf\uff0c4-64 \u4f4d'})
            code = code
        else:
            code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))
        note = data.get('note', '')
        game_name = data.get('game_name', '')
        existing = AuthCode.query.filter_by(auth_code=code).first()
        if existing:
            return jsonify({'success': False, 'message': '\u5bf9\u63a5\u7801\u5df2\u5b58\u5728'})
        ac = AuthCode(
            auth_code=code,
            user_email=session.get('email', ''),
            user_note=note,
            game_name=game_name,
            inventory_count=0,
            status='active'
        )
        db.session.add(ac)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u521b\u5efa\u6210\u529f', 'auth_code': code})
    
    # allow non-login for iframe
    user_email = session.get('email', '')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 100, type=int)
    
    _u = User.query.get(session.get('user_id')) if session.get('user_id') else None
    if _u and _u.is_admin:
        query = AuthCode.query
    elif user_email:
        query = AuthCode.query.filter_by(user_email=user_email)
    else:
        query = AuthCode.query
    total = query.count()
    pages = (total + per_page - 1) // per_page
    codes = query.order_by(AuthCode.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
    
    return jsonify({
        'success': True,
        'data': [{
            'id': c.id,
            'auth_code': c.auth_code,
            'user_email': c.user_email,
            'user_note': c.user_note or '',
            'inventory_count': Inventory.query.filter_by(auth_code=c.auth_code, is_used=False).count(),
            'game_name': c.game_name or '',
            'status': c.status or 'active',
            'create_time': c.created_at.strftime('%Y-%m-%d %H:%M:%S')
        } for c in codes],
        'pagination': {
            'page': page,
            'pages': pages,
            'per_page': per_page,
            'total': total
        }
    })


@api_bp.route('/auth_codes/<int:code_id>/toggle_status', methods=['POST'])
def toggle_auth_code_status(code_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    code = AuthCode.query.get(code_id)
    if not code:
        return jsonify({'success': False, 'message': '\u5bf9\u63a5\u7801\u4e0d\u5b58\u5728'})
    code.status = 'disabled' if code.status == 'active' else 'active'
    db.session.commit()
    return jsonify({'success': True, 'status': code.status, 'message': '\u5df2' + ('\u542f\u7528' if code.status == 'active' else '\u505c\u7528')})


@api_bp.route('/auth_codes/<int:code_id>/delete', methods=['DELETE', 'POST'])
def delete_auth_code_item(code_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    code = AuthCode.query.get(code_id)
    if not code:
        return jsonify({'success': False, 'message': '\u5bf9\u63a5\u7801\u4e0d\u5b58\u5728'})
    try:
        # Delete related inventory first
        Inventory.query.filter_by(auth_code=code.auth_code).delete()
        db.session.delete(code)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u5220\u9664\u5bf9\u63a5\u7801\u53ca\u5173\u8054\u5e93\u5b58'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


# DUPLICATE
@api_bp.route('/auth_codes/old_batch_delete', methods=['POST'])
def old_batch_delete_auth_codes():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    data = request.get_json()
    if not data or not isinstance(data.get('ids'), list) or len(data['ids']) == 0:
        return jsonify({'success': False, 'message': '\u8bf7\u63d0\u4f9bids\u5217\u8868'})
    ids = data['ids']
    try:
        for code_id in ids:
            code = AuthCode.query.get(int(code_id))
            if code:
                Inventory.query.filter_by(auth_code=code.auth_code).delete()
                db.session.delete(code)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u5220\u9664 ' + str(len(ids)) + ' \u4e2a\u5bf9\u63a5\u7801\u53ca\u5173\u8054\u5e93\u5b58'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/private_games', methods=['GET', 'POST'])
def get_private_games():
    if request.method == 'POST':
        user_id = login_required()
        if not user_id:
            return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    
    if request.method == 'POST':
        data = request.get_json()
        if not data or not data.get('name') or not data.get('appid') or not data.get('package_name'):
            return jsonify({'success': False, 'message': '\u7f3a\u5c11\u5fc5\u8981\u53c2\u6570\uff08\u6e38\u620f\u540d\u3001AppID\u3001\u5305\u540d\uff09'})
        existing = PrivateGame.query.filter_by(appid=data['appid'], user_email=session.get('email', '')).first()
        if existing:
            return jsonify({'success': False, 'message': '\u6b64AppID\u5df2\u5b58\u5728'})
        game = PrivateGame(
            name=data['name'],
            appid=data['appid'],
            package_name=data['package_name'],
            api_url=data.get('api_url', ''),
            icon_url=data.get('icon_url', ''),
            user_email=session.get('email', '')
        )
        db.session.add(game)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u521b\u5efa\u6210\u529f', 'id': game.id})
    
    user_email = session.get('email', '')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 100, type=int)
    
    _u = User.query.get(session.get('user_id')) if session.get('user_id') else None
    if _u and _u.is_admin:
        query = PrivateGame.query
    else:
        query = PrivateGame.query.filter_by(user_email=user_email)
    total = query.count()
    pages = (total + per_page - 1) // per_page
    games = query.order_by(PrivateGame.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
    
    return jsonify({
        'success': True,
        'data': [{
            'id': g.id,
            'name': g.name,
            'appid': g.appid,
            'package_name': g.package_name,
            'api_url': g.api_url,
            'icon_url': g.icon_url or '',
            'created_time': g.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'user_email': g.user_email
        } for g in games],
        'pagination': {
            'page': page,
            'pages': pages,
            'per_page': per_page,
            'total': total
        }
    })


@api_bp.route('/private_games/<int:game_id>/delete', methods=['POST', 'DELETE'])
def delete_private_game(game_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    game = PrivateGame.query.get(game_id)
    if not game:
        return jsonify({'success': False, 'message': '\u6e38\u620f\u4e0d\u5b58\u5728'})
    try:
        db.session.delete(game)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u5220\u9664'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/private_games/batch_delete', methods=['POST'])
def batch_delete_private_games():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    data = request.get_json()
    if not data or not isinstance(data.get('ids'), list) or len(data['ids']) == 0:
        return jsonify({'success': False, 'message': '\u8bf7\u63d0\u4f9bids\u5217\u8868'})
    ids = data['ids']
    try:
        for game_id in ids:
            game = PrivateGame.query.get(int(game_id))
            if game:
                db.session.delete(game)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u5220\u9664 ' + str(len(ids)) + ' \u4e2a\u6e38\u620f'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/private_games/<int:game_id>/update', methods=['POST'])
def update_private_game(game_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    game = PrivateGame.query.get(game_id)
    if not game:
        return jsonify({'success': False, 'message': '\u6e38\u620f\u4e0d\u5b58\u5728'})
    if request.is_json:
        data = request.get_json()
    else:
        data = request.form.to_dict()
    if not data:
        return jsonify({'success': False, 'message': '\u65e0\u53c2\u6570'})
    try:
        if data.get('name'):
            game.name = data['name']
        if data.get('appid'):
            game.appid = data['appid']
        if data.get('package_name'):
            game.package_name = data['package_name']
        if 'icon_url' in data:
            game.icon_url = data['icon_url']
        if 'api_url' in data:
            game.api_url = data['api_url']
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u4fdd\u5b58'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/public_games', methods=['GET', 'POST'])
def get_public_games():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 100, type=int)
    
    if request.method == 'POST':
        user_id = login_required()
        if not user_id:
            return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
        data = request.get_json()
        if not data or not data.get('name') or not data.get('appid') or not data.get('package_name'):
            return jsonify({'success': False, 'message': '\u7f3a\u5c11\u5fc5\u8981\u53c2\u6570\uff08\u6e38\u620f\u540d\u3001AppID\u3001\u5305\u540d\uff09'})
        existing = PublicGame.query.filter_by(appid=data['appid']).first()
        if existing:
            return jsonify({'success': False, 'message': '\u6b64AppID\u5df2\u5b58\u5728'})
        game = PublicGame(
            name=data['name'],
            appid=data['appid'],
            package_name=data['package_name'],
            api_url=data.get('api_url', ''),
            icon_url=data.get('icon_url', '')
        )
        db.session.add(game)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u521b\u5efa\u6210\u529f', 'id': game.id})
    
    search = (request.args.get('search') or '').strip()
    query = PublicGame.query
    if search:
        query = query.filter(db.or_(
            PublicGame.name.ilike('%' + search + '%'),
            PublicGame.appid.ilike('%' + search + '%'),
            PublicGame.package_name.ilike('%' + search + '%')
        ))
    total = query.count()
    pages = (total + per_page - 1) // per_page
    games = query.order_by(PublicGame.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
    
    return jsonify({
        'success': True,
        'data': [{
            'id': g.id,
            'name': g.name,
            'appid': g.appid,
            'package_name': g.package_name,
            'api_url': g.api_url,
            'icon_url': g.icon_url or '',
            'created_time': g.created_at.strftime('%Y-%m-%d %H:%M:%S')
        } for g in games],
        'pagination': {
            'page': page,
            'pages': pages,
            'per_page': per_page,
            'total': total
        }
    })


@api_bp.route('/public_games/<int:game_id>/delete', methods=['POST', 'DELETE'])
def delete_public_game(game_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    game = PublicGame.query.get(game_id)
    if not game:
        return jsonify({'success': False, 'message': '\u6e38\u620f\u4e0d\u5b58\u5728'})
    try:
        db.session.delete(game)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u5220\u9664'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/public_games/<int:game_id>/update', methods=['POST'])
def update_public_game(game_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    game = PublicGame.query.get(game_id)
    if not game:
        return jsonify({'success': False, 'message': '\u6e38\u620f\u4e0d\u5b58\u5728'})
    if request.is_json:
        data = request.get_json()
    else:
        data = request.form.to_dict()
    if not data:
        return jsonify({'success': False, 'message': '\u65e0\u53c2\u6570'})
    try:
        if data.get('name'):
            game.name = data['name']
        if data.get('appid'):
            game.appid = data['appid']
        if data.get('package_name'):
            game.package_name = data['package_name']
        if 'icon_url' in data:
            game.icon_url = data['icon_url']
        if 'api_url' in data:
            game.api_url = data['api_url']
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u4fdd\u5b58'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/public_games/batch_delete', methods=['POST'])
def batch_delete_public_games():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    data = request.get_json()
    if not data or not isinstance(data.get('ids'), list) or len(data['ids']) == 0:
        return jsonify({'success': False, 'message': '\u8bf7\u63d0\u4f9bids\u5217\u8868'})
    ids = data['ids']
    try:
        for game_id in ids:
            game = PublicGame.query.get(int(game_id))
            if game:
                db.session.delete(game)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u5220\u9664 ' + str(len(ids)) + ' \u4e2a\u6e38\u620f'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/game_submit', methods=['GET'])
def get_game_submits():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 100, type=int)
    
    query = GameSubmit.query
    total = query.count()
    pages = (total + per_page - 1) // per_page
    submits = query.order_by(GameSubmit.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
    
    return jsonify({
        'success': True,
        'data': [{
            'id': s.id,
            'game_name': s.game_name,
            'description': s.description or '',
            'download_url': s.download_url or '',
            'user_email': s.user_email,
            'status': s.status,
            'created_time': s.created_at.strftime('%Y-%m-%d %H:%M:%S')
        } for s in submits],
        'pagination': {
            'page': page,
            'pages': pages,
            'per_page': per_page,
            'total': total
        }
    })


@api_bp.route('/fetch_code/start', methods=['POST'])
def fetch_code_start():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    
    data = request.get_json()
    game_id = data.get('game_id')
    auth_code_id = data.get('auth_code_id')
    
    game = PrivateGame.query.get(game_id)
    auth_code = AuthCode.query.get(auth_code_id)
    
    if not game or not auth_code:
        return jsonify({'success': False, 'message': '\u6e38\u620f\u6216\u5bf9\u7801\u4e0d\u5b58\u5728'})
    
    session_uuid = str(uuid.uuid4()).replace('-', '')
    redirect_uri = f'http://192.168.50.133:99/api/fetch_code/callback?uuid={session_uuid}'
    
    # Build WeChat OAuth authorize URL
    wechat_auth_url = (
        f'https://open.weixin.qq.com/connect/oauth2/authorize'
        f'?appid={game.appid}'
        f'&redirect_uri={redirect_uri}'
        f'&response_type=code'
        f'&scope=snsapi_userinfo'
        f'&state={auth_code.auth_code}'
        f'#wechat_redirect'
    )
    
    auth_session = AuthSession(
        uuid=session_uuid,
        auth_code_id=auth_code_id,
        status='pending',
        data=json_module.dumps({
            'game_id': game_id,
            'appid': game.appid,
            'package_name': game.package_name,
            'game_name': game.name
        })
    )
    db.session.add(auth_session)
    db.session.commit()
    
    from qrcode_utils import generate_qrcode_base64
    qr_b64 = generate_qrcode_base64(wechat_auth_url)
    
    return jsonify({
        'success': True,
        'uuid': session_uuid,
        'qrcode': f'data:image/png;base64,{qr_b64}'
    })


@api_bp.route('/fetch_code/callback', methods=['GET'])
def fetch_code_callback():
    code = request.args.get('code', '')
    state = request.args.get('state', '')
    _uuid = request.args.get('uuid', '')
    
    auth_session = AuthSession.query.filter_by(uuid=_uuid).first()
    if not auth_session:
        return jsonify({'success': False, 'message': 'session\u4e0d\u5b58\u5728'})
    
    auth_session.status = 'completed'
    auth_session.code = code
    auth_session.updated_at = datetime.now()
    
    # Parse game info from data
    session_data = json_module.loads(auth_session.data) if auth_session.data else {}
    
    # Get auth code info
    ac = AuthCode.query.get(auth_session.auth_code_id)
    
    # Build return_code and save to inventory
    return_code = f'{session_data.get("appid","")}://oauth?code={code}&state={state}'
    
    inv = Inventory(
        auth_code_id=auth_session.auth_code_id,
        auth_code=ac.auth_code if ac else '',
        user_email=session.get('email', ''),
        game_name=session_data.get('game_name', ''),
        game_icon='',
        appid=session_data.get('appid', ''),
        package_name=session_data.get('package_name', ''),
        return_code=return_code
    )
    db.session.add(inv)
    
    if ac:
        ac.inventory_count = (ac.inventory_count or 0) + 1
    
    db.session.commit()
    
    # Render success page with code
    return f'''<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>授权结果</title>
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,sans-serif;background:#1a1a2e;color:#e0e0e0;display:flex;align-items:center;justify-content:center;min-height:100vh}}
.card{{background:#1e2a4a;border-radius:12px;padding:24px;max-width:400px;width:90%;text-align:center}}
h3{{color:#00b894;margin-bottom:16px;font-size:18px}}
.code-box{{background:#16213e;padding:16px;border-radius:8px;word-break:break-all;font-family:monospace;font-size:13px;color:#fff;margin-bottom:16px}}
.btn{{display:inline-block;padding:10px 24px;background:#00b894;border:none;border-radius:8px;color:#fff;cursor:pointer;font-size:14px;text-decoration:none;margin-top:8px;margin-right:8px}}
.info{{font-size:12px;color:#999;margin-top:12px}}
</style>
</head><body>
<div class="card">
<h3>✓ 已保存到库存</h3>
<p style="margin-bottom:12px;font-size:14px;color:#ccc">授权码：</p>
<div class="code-box" id="codeDisplay">{code}</div>
<button class="btn" onclick="copyCode()">复制 Code</button>
<a class="btn" style="background:#6c5ce7" href="/fetch_code">返回</a>
</div>
<script>
function copyCode(){{
    navigator.clipboard.writeText(document.getElementById('codeDisplay').textContent);
}}
</script>
</body></html>'''


@api_bp.route('/fetch_code/status', methods=['GET'])
def fetch_code_status():
    _uuid = request.args.get('uuid', '')
    auth_session = AuthSession.query.filter_by(uuid=_uuid).first()
    if not auth_session:
        return jsonify({'status': 'error', 'message': 'session\u4e0d\u5b58\u5728'})
    
    return jsonify({
        'status': auth_session.status,
        'code': auth_session.code if auth_session.status == 'completed' else None,
        'return_code': None
    })


@api_bp.route('/mark_inventory_used', methods=['POST', 'GET'])
def mark_inventory_used():
    inv_id = request.args.get('id', type=int)
    data = request.get_json(silent=True)
    if data and data.get('id'):
        inv_id = int(data['id'])
    is_used_val = 1
    if data and 'is_used' in data:
        is_used_val = int(data['is_used'])
    elif request.args.get('is_used') is not None:
        is_used_val = int(request.args.get('is_used'))
    if not inv_id:
        return jsonify({'success': False, 'message': '\u7f3a\u5c11id\u53c2\u6570'})
    item = Inventory.query.get(inv_id)
    if not item:
        return jsonify({'success': False, 'message': '\u5e93\u5b58\u4e0d\u5b58\u5728'})
    try:
        item.is_used = is_used_val
        db.session.commit()
        status_text = '\u5df2\u7528' if is_used_val else '\u672a\u7528'
        return jsonify({'success': True, 'message': '\u5df2\u8bbe\u4e3a' + status_text, 'is_used': is_used_val})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/delete_inventory', methods=['DELETE', 'GET'])
def delete_inventory():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'})
    inv_id = request.args.get('id', type=int)
    if not inv_id:
        return jsonify({'success': False, 'message': '\u7f3a\u5c11id\u53c2\u6570'})
    item = Inventory.query.get(inv_id)
    if not item:
        return jsonify({'success': False, 'message': '\u5e93\u5b58\u4e0d\u5b58\u5728'})
    try:
        db.session.delete(item)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u5220\u9664'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/delete_inventory_batch', methods=['POST'])
def delete_inventory_batch():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    data = request.get_json()
    if not data or not isinstance(data.get('ids'), list) or len(data['ids']) == 0:
        return jsonify({'success': False, 'message': '\u8bf7\u63d0\u4f9bids\u5217\u8868'})
    ids = data['ids']
    try:
        for inv_id in ids:
            item = Inventory.query.get(int(inv_id))
            if item:
                db.session.delete(item)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u5220\u9664 ' + str(len(ids)) + ' \u6761\u5e93\u5b58'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/user_inventory', methods=['GET', 'POST'])
def user_inventory():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    
    if request.method == 'POST':
        data = request.get_json()
        # 去重：同一个对接码 + appid + 返回码 已经存过就不再插
        _dup = Inventory.query.filter_by(
            auth_code_id=data.get('auth_code_id', 0),
            appid=data.get('appid', ''),
            return_code=data.get('return_code', '')
        ).first()
        if _dup:
            return jsonify({'success': True, 'message': '已存在库存中，已跳过', 'duplicated': True, 'id': _dup.id})
        item = Inventory(
            auth_code_id=data.get('auth_code_id', 0),
            auth_code=data.get('auth_code', ''),
            user_email=session.get('email', ''),
            game_name=data.get('game_name', ''),
            game_icon=data.get('game_icon', ''),
            appid=data.get('appid', ''),
            package_name=data.get('package_name', ''),
            return_code=data.get('return_code', ''),
            user_note=data.get('user_note', '')
        )
        db.session.add(item)
        
        # Increment inventory count on auth_code
        auth_code = AuthCode.query.get(data.get('auth_code_id', 0))
        if auth_code:
            auth_code.inventory_count = (auth_code.inventory_count or 0) + 1
        
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u4fdd\u5b58\u5230\u5e93\u5b58'})
    
    else:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 100, type=int)
        
        _u = User.query.get(session.get('user_id')) if session.get('user_id') else None
        if _u and _u.is_admin:
            query = Inventory.query
        else:
            query = Inventory.query.filter_by(user_email=session.get('email', ''))
        total = query.count()
        pages = (total + per_page - 1) // per_page
        items = query.order_by(Inventory.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
        
        return jsonify({
            'success': True,
            'data': [{
                'id': i.id,
                'auth_code_id': i.auth_code_id,
                'auth_code': i.auth_code,
                'user_email': i.user_email,
                'game_name': i.game_name,
                'game_icon': i.game_icon,
                'appid': i.appid,
                'package_name': i.package_name,
                'return_code': i.return_code,
                'user_note': i.user_note,
                'is_used': i.is_used,
                'created_time': i.created_at.strftime('%Y-%m-%d %H:%M:%S') if i.created_at else ''
            } for i in items],
            'pagination': {
                'page': page,
                'pages': pages,
                'per_page': per_page,
                'total': total
            }
        })


@api_bp.route('/profile', methods=['GET'])
def profile():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import User, Card
    user = User.query.get(user_id)
    if not user:
        return jsonify({'success': False, 'message': '\u7528\u6237\u4e0d\u5b58\u5728'})
    card_key = session.get('card_key', '')
    card = Card.query.filter_by(card_key=card_key).first() if card_key else None
    return jsonify({
        'success': True,
        'email': user.email,
        'nickname': user.nickname or '',
        'avatar': user.avatar or '',
        'card_key': card_key,
        'card_active': card.is_active if card else False,
        'expires_at': card.expires_at.strftime('%Y-%m-%d %H:%M:%S') if card and card.expires_at else '-',
        'created_at': user.created_at.strftime('%Y-%m-%d %H:%M:%S') if user.created_at else '-'
    })


@api_bp.route('/cards', methods=['GET'])
def get_cards():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import Card, User
    cards = Card.query.order_by(Card.id.desc()).all()
    result = []
    for c in cards:
        user = User.query.get(c.user_id)
        result.append({
            'id': c.id,
            'card_key': c.card_key or '',
            'user_email': user.email if user else '-',
            'is_active': c.is_active or False,
            'machine_code': c.machine_code or '',
            'activated_at': c.activated_at.strftime('%Y-%m-%d %H:%M:%S') if c.activated_at else '-',
            'expires_at': c.expires_at.strftime('%Y-%m-%d %H:%M:%S') if c.expires_at else '-',
            'created_at': c.created_at.strftime('%Y-%m-%d %H:%M:%S') if c.created_at else ''
        })
    return jsonify({'success': True, 'data': result})


@api_bp.route('/cards/batch_generate', methods=['POST'])
def batch_generate_cards():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import Card, User
    from datetime import timedelta
    data = request.get_json()
    count = int(data.get('count', 5)) if data else 5
    if count < 1 or count > 200:
        return jsonify({'success': False, 'message': '\u6570\u91cf\u8303\u56f4 1-200'})
    expire_days = int(data.get('expire_days', 30)) if data else 30
    target_user = None
    user_email = data.get('user_email') if data else None
    if user_email:
        target_user = User.query.filter_by(email=user_email.strip()).first()
        if not target_user:
            return jsonify({'success': False, 'message': '\u7528\u6237\u4e0d\u5b58\u5728: ' + user_email})
    generated = []
    try:
        for _ in range(count):
            card_key = Card.generate_card_key()
            while Card.query.filter_by(card_key=card_key).first():
                card_key = Card.generate_card_key()
            card = Card(
                card_key=card_key,
                user_id=target_user.id if target_user else None,
                machine_code='',
                is_active=False,
                # expire_days <= 0 → 永久卡（不激活不过期）
                expires_at=(datetime.now() + timedelta(days=expire_days)) if expire_days > 0 else None
            )
            db.session.add(card)
            generated.append(card_key)
        db.session.commit()
        return jsonify({'success': True, 'cards': generated, 'count': len(generated)})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/cards/<int:card_id>/delete', methods=['POST'])
def delete_card(card_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import Card
    card = Card.query.get(card_id)
    if not card:
        return jsonify({'success': False, 'message': '\u5361\u5bc6\u4e0d\u5b58\u5728'})
    try:
        db.session.delete(card)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5361\u5bc6\u5df2\u5220\u9664'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/cards/<int:card_id>/update_expiry', methods=['POST'])
def update_card_expiry(card_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import Card
    from datetime import datetime as dt
    card = Card.query.get(card_id)
    if not card:
        return jsonify({'success': False, 'message': '\u5361\u5bc6\u4e0d\u5b58\u5728'})
    data = request.get_json()
    if not data or not data.get('expires_at'):
        return jsonify({'success': False, 'message': '\u8bf7\u63d0\u4f9b expires_at'})
    try:
        card.expires_at = dt.strptime(data['expires_at'], '%Y-%m-%d %H:%M:%S')
        db.session.commit()
        return jsonify({'success': True, 'message': '\u8fc7\u671f\u65f6\u95f4\u5df2\u66f4\u65b0'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/cards/batch_delete', methods=['POST'])
def batch_delete_cards():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import Card
    data = request.get_json()
    ids = data.get('ids', []) if data else []
    if not ids:
        return jsonify({'success': False, 'message': '\u8bf7\u63d0\u4f9b\u8981\u5220\u9664\u7684 ids'})
    try:
        count = Card.query.filter(Card.id.in_(ids)).delete(synchronize_session=False)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u5220\u9664 ' + str(count) + ' \u5f20\u5361\u5bc6'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/users/batch_delete', methods=['POST'])
def batch_delete_users():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import User, Card
    data = request.get_json()
    ids = data.get('ids', []) if data else []
    if not ids:
        return jsonify({'success': False, 'message': '\u8bf7\u63d0\u4f9b\u8981\u5220\u9664\u7684 ids'})
    # Remove self from ids
    ids = [i for i in ids if i != user_id]
    if not ids:
        return jsonify({'success': False, 'message': '\u4e0d\u80fd\u5220\u9664\u81ea\u5df1'})
    try:
        Card.query.filter(Card.user_id.in_(ids)).delete(synchronize_session=False)
        count = User.query.filter(User.id.in_(ids)).delete(synchronize_session=False)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u5220\u9664 ' + str(count) + ' \u4e2a\u7528\u6237\u53ca\u5173\u8054\u5361\u5bc6'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/users/create', methods=['POST'])
def create_user():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import User, Card
    from datetime import timedelta
    data = request.get_json()
    if not data or not data.get('email') or not data.get('password'):
        return jsonify({'success': False, 'message': '\u8bf7\u63d0\u4f9b\u90ae\u7bb1\u548c\u5bc6\u7801'})
    email = data['email'].strip()
    password = data['password']
    if len(password) < 6:
        return jsonify({'success': False, 'message': '\u5bc6\u7801\u81f3\u5c116\u4f4d'})
    existing = User.query.filter_by(email=email).first()
    if existing:
        return jsonify({'success': False, 'message': '\u90ae\u7bb1\u5df2\u5b58\u5728'})
    expire_days = data.get('expire_days', 30)
    card_key = data.get('card_key', '').strip()
    if not card_key:
        card_key = Card.generate_card_key()
    try:
        user = User(email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        card = Card(
            card_key=card_key,
            user_id=user.id,
            machine_code='',
            is_active=False,
            # expire_days <= 0 → 永久卡（不激活不过期）
            expires_at=(datetime.now() + timedelta(days=int(expire_days))) if int(expire_days) > 0 else None
        )
        db.session.add(card)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u521b\u5efa\u6210\u529f', 'email': email, 'card_key': card_key})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/users/<int:target_id>/delete', methods=['POST'])
def delete_user(target_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import User, Card, AuthCode
    user = User.query.get(target_id)
    if not user:
        return jsonify({'success': False, 'message': '\u7528\u6237\u4e0d\u5b58\u5728'})
    if user.id == user_id:
        return jsonify({'success': False, 'message': '\u4e0d\u80fd\u5220\u9664\u81ea\u5df1'})
    try:
        Card.query.filter_by(user_id=target_id).delete()
        db.session.delete(user)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u5220\u9664\u7528\u6237\u53ca\u5173\u8054\u5361\u5bc6'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/users/<int:target_id>/reset_password', methods=['POST'])
def reset_user_password(target_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import User
    import random, string
    user = User.query.get(target_id)
    if not user:
        return jsonify({'success': False, 'message': '\u7528\u6237\u4e0d\u5b58\u5728'})
    data = request.get_json() or {}
    new_password = data.get('password', '').strip()
    if not new_password:
        new_password = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
    try:
        user.set_password(new_password)
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5bc6\u7801\u5df2\u91cd\u7f6e', 'new_password': new_password})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})



@api_bp.route('/users/<int:target_id>/set_password', methods=['POST'])
def set_user_password(target_id):
    """管理员直接修改任意用户的密码"""
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    from models import User
    me = User.query.get(user_id)
    if not me or not me.is_admin:
        return jsonify({'success': False, 'message': '无权限'})
    user = User.query.get(target_id)
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'})
    data = request.get_json() or {}
    new_password = (data.get('password') or '').strip()
    if len(new_password) < 6:
        return jsonify({'success': False, 'message': '密码至少6位'})
    try:
        user.set_password(new_password)
        db.session.commit()
        return jsonify({'success': True, 'message': '密码已修改', 'email': user.email})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/users/change_any_password', methods=['POST'])
def change_any_password():
    """管理员批量改任意用户密码 body: {ids:[...], password} or {ids, mode:'random'}"""
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    from models import User
    import random, string
    me = User.query.get(user_id)
    if not me or not me.is_admin:
        return jsonify({'success': False, 'message': '无权限'})
    data = request.get_json() or {}
    ids = data.get('ids') or []
    if not ids:
        return jsonify({'success': False, 'message': '请先选择用户'})
    password = (data.get('password') or '').strip()
    mode = (data.get('mode') or '').strip()
    if mode != 'random' and len(password) < 6:
        return jsonify({'success': False, 'message': '密码至少6位'})
    results = []
    changed = 0
    try:
        for tid in ids:
            u = User.query.get(int(tid))
            if not u:
                results.append({'id': tid, 'email': '', 'password': '', 'ok': False, 'message': '用户不存在'})
                continue
            newpw = ''.join(random.choices(string.ascii_letters + string.digits, k=10)) if mode == 'random' else password
            u.set_password(newpw)
            changed += 1
            results.append({'id': u.id, 'email': u.email, 'password': newpw, 'ok': True, 'message': '已修改'})
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})
    return jsonify({'success': True, 'message': '共修改 %d 个账号密码' % changed,
                    'changed': changed, 'results': results})


@api_bp.route('/users/<int:target_id>/set_admin', methods=['POST'])
def set_user_admin(target_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import User
    me = User.query.get(user_id)
    if not me or not me.is_admin:
        return jsonify({'success': False, 'message': '\u65e0\u6743\u9650'})
    user = User.query.get(target_id)
    if not user:
        return jsonify({'success': False, 'message': '\u7528\u6237\u4e0d\u5b58\u5728'})
    if user.is_admin:
        return jsonify({'success': False, 'message': '\u5df2\u7ecf\u662f\u7ba1\u7406\u5458'})
    try:
        user.is_admin = True
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u8bbe\u4e3a\u7ba1\u7406\u5458'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/users/<int:target_id>/unset_admin', methods=['POST'])
def unset_user_admin(target_id):
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import User
    me = User.query.get(user_id)
    if not me or not me.is_admin:
        return jsonify({'success': False, 'message': '\u65e0\u6743\u9650'})
    if target_id == user_id:
        return jsonify({'success': False, 'message': '\u4e0d\u80fd\u53d6\u6d88\u81ea\u5df1\u7684\u7ba1\u7406\u5458'})
    user = User.query.get(target_id)
    if not user:
        return jsonify({'success': False, 'message': '\u7528\u6237\u4e0d\u5b58\u5728'})
    if not user.is_admin:
        return jsonify({'success': False, 'message': '\u4e0d\u662f\u7ba1\u7406\u5458'})
    try:
        user.is_admin = False
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u53d6\u6d88\u7ba1\u7406\u5458'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/fetch_code_yyb', methods=['POST'])
def fetch_code_yyb():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    data = request.get_json()
    if not data or not data.get('auth_code_id'):
        return jsonify({'success': False, 'message': '\u8bf7\u63d0\u4f9b\u5bf9\u63a5\u7801ID'})
    auth_code_id = data['auth_code_id']
    game_name = data.get('game_name', '')
    from models import PrivateGame, PublicGame, AuthCode
    import requests as http_requests
    appid = None
    pkg = None
    if game_name:
        game = PrivateGame.query.filter_by(name=game_name).first()
        if game:
            appid = game.appid
            pkg = game.package_name
        if not appid:
            game = PublicGame.query.filter_by(name=game_name).first()
            if game:
                appid = game.appid
                pkg = game.package_name
    if not appid:
        return jsonify({'success': False, 'message': '\u672a\u627e\u5230\u6e38\u620f ' + game_name})
    try:
        try:
            h = http_requests.get('http://127.0.0.1:8000/health', timeout=5, proxies={'http':'','https':''})
            if h.status_code != 200:
                return jsonify({'success': False, 'message': 'yyb\u670d\u52a1\u672a\u542f\u52a8 (\u72b6\u6001\u7801: ' + str(h.status_code) + ')'})
        except Exception:
            return jsonify({'success': False, 'message': 'yyb\u670d\u52a1\u672a\u542f\u52a8\uff0c\u8bf7\u5148\u542f\u52a8 yyb-go.exe'})
        # ref: 优先用前端传的，否则从 yyb 取第一个 alive 账号
        ref = data.get('ref', '')
        if not ref:
            try:
                accts_resp = http_requests.get('http://127.0.0.1:8000/accounts', timeout=5, proxies={'http':'','https':''})
                accts_data = accts_resp.json()
                if accts_data.get('code') == 0 and accts_data.get('data'):
                    alive = [a for a in accts_data['data'] if a.get('status') == 'alive']
                    if alive:
                        ref = str(alive[0]['id'])
            except:
                pass
        if not ref:
            return jsonify({'success': False, 'message': '\u65e0\u53ef\u7528\u7684yyb\u8d26\u53f7\uff0c\u8bf7\u5148\u626b\u7801\u767b\u5f55'})
        r = http_requests.post('http://127.0.0.1:8000/wxapp/getCode', json={
            'ref': ref,
            'app_id': appid
        }, timeout=15, proxies={'http':'','https':''})
        result = r.json()
        if not result:
            return jsonify({'success': False, 'message': 'yyb返回空响应'})
        data = result.get('data', {})
        inner = data.get('result', {})
        if inner.get('errMsg') == 'login:ok' and inner.get('code'):
            code = inner['code']
            return_code = appid + '://oauth?code=' + code + '&state=yyb_fetch'
            ac = AuthCode.query.get(auth_code_id)
            if not ac:
                return jsonify({'success': False, 'message': '\u5bf9\u63a5\u7801\u4e0d\u5b58\u5728'})
            inv = Inventory(
                auth_code_id=auth_code_id,
                auth_code=ac.auth_code,
                user_email=session.get('email', ''),
                game_name=game_name,
                game_icon='',
                appid=appid,
                package_name=pkg or '',
                return_code=return_code,
                is_used=False,
                user_note='\u901a\u8fc7yyb\u83b7\u53d6_code',
                created_at=datetime.now()
            )
            db.session.add(inv)
            db.session.commit()
            return jsonify({'success': True, 'message': '\u5df2\u901a\u8fc7yyb\u83b7\u53d6code\u5e76\u5199\u5165\u5e93\u5b58', 'code': code, 'inventory_id': inv.id})
        else:
            return jsonify({'success': False, 'message': 'yyb\u83b7\u53d6code\u5931\u8d25: ' + json_module.dumps(result, ensure_ascii=False)})
    except Exception as e:
        return jsonify({'success': False, 'message': 'yyb\u8c03\u7528\u5f02\u5e38: ' + str(e)})


@api_bp.route('/manual_add_inventory', methods=['GET', 'POST'])
def manual_add_inventory():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '\u672a\u767b\u5f55'}), 401
    from models import Inventory, AuthCode, PublicGame
    if request.is_json:
        data = request.get_json()
    else:
        data = request.form.to_dict()
    if not data:
        return jsonify({'success': False, 'message': '\u8bf7\u63d0\u4f9b\u53c2\u6570'})
    auth_code_id = data.get('auth_code_id')
    code = data.get('code', '').strip()
    if not auth_code_id or not code:
        return jsonify({'success': False, 'message': '\u7f3a\u5c11\u5fc5\u8981\u53c2\u6570 (auth_code_id / code)'})
    ac = AuthCode.query.get(auth_code_id)
    if not ac:
        return jsonify({'success': False, 'message': '\u5bf9\u63a5\u7801\u4e0d\u5b58\u5728'})
    try:
        appid = data.get('appid', '')
        pkg = data.get('package_name', '')
        game_name = data.get('game_name', ac.game_name or '')
        if not appid:
            game = PublicGame.query.filter_by(name=game_name).first()
            if game:
                appid = game.appid or ''
                pkg = pkg or game.package_name or ''
        return_code = appid + '://oauth?code=' + code + '&state=manual' if appid else code
        inv = Inventory(
            auth_code_id=auth_code_id,
            auth_code=ac.auth_code,
            user_email=session.get('email', ''),
            game_name=game_name,
            game_icon='',
            appid=appid,
            package_name=pkg or '',
            return_code=return_code,
            is_used=False,
            user_note='\u624b\u52a8\u5f55\u5165_code',
            created_at=datetime.now()
        )
        db.session.add(inv)
        if ac.inventory_count is None:
            ac.inventory_count = 0
        ac.inventory_count += 1
        db.session.commit()
        return jsonify({'success': True, 'message': '\u5df2\u624b\u52a8\u5f55\u5165code\u5230\u5e93\u5b58', 'inventory_id': inv.id})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/yyb_accounts', methods=['GET', 'POST'])
def yyb_accounts():
    try:
        import requests as http_requests
        r = http_requests.get('http://127.0.0.1:8000/accounts', timeout=5)
        data = r.json()
        if data.get('code') == 0:
            return jsonify({'success': True, 'data': data.get('data', [])})
        else:
            return jsonify({'success': False, 'data': []})
    except Exception as e:
        return jsonify({'success': False, 'data': [], 'message': str(e)})


@api_bp.route('/yyb_qr', methods=['POST'])
def yyb_qr():
    try:
        import requests as http_requests
        r = http_requests.post('http://127.0.0.1:8000/qr?as_base64=true', json={}, timeout=20)
        data = r.json()
        if data.get('code') == 0:
            sid = data['data']['session_id']
            b64 = data['data']['image_base64']
            if not b64.startswith('data:'):
                b64 = 'data:image/jpeg;base64,' + b64
            return jsonify({'success': True, 'session_id': sid, 'image': b64})
        else:
            return jsonify({'success': False, 'message': data.get('msg', '\u751f\u6210\u5931\u8d25')})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/yyb_qr_poll', methods=['GET'])
def yyb_qr_poll():
    sid = request.args.get('session_id', '')
    if not sid:
        return jsonify({'status': 'error', 'message': '\u7f3a\u5c11session_id'})
    try:
        import requests as http_requests
        r = http_requests.get('http://127.0.0.1:8000/qr/' + sid + '/poll', timeout=20)
        data = r.json()
        if data.get('code') == 0:
            return jsonify({'status': data['data'].get('status', 'pending')})
        else:
            return jsonify({'status': 'error', 'message': data.get('msg', '')})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})


@api_bp.route('/yyb_qr_confirm', methods=['POST'])
def yyb_qr_confirm():
    sid = request.get_json().get('session_id', '')
    if not sid:
        return jsonify({'success': False, 'message': '\u7f3a\u5c11session_id'})
    try:
        import requests as http_requests
        r = http_requests.post('http://127.0.0.1:8000/qr/' + sid + '/confirm', json={}, timeout=20)
        data = r.json()
        return jsonify({'success': data.get('code') == 0, 'data': data.get('data', {}), 'message': data.get('msg', '')})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@api_bp.route('/update_profile', methods=['POST'])
def update_profile():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    from models import User
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': '无数据'})
    user = User.query.get(user_id)
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'})
    try:
        if 'nickname' in data:
            user.nickname = data['nickname']
        if 'avatar' in data:
            user.avatar = data['avatar']
        db.session.commit()
        return jsonify({'success': True, 'message': '已更新'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/upload_avatar', methods=['POST'])
def upload_avatar():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': '没有文件'})
    import os
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'message': '文件名为空'})
    from models import User
    user = User.query.get(user_id)
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'})
    ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else 'jpg'
    import time
    filename = 'avatar_'+str(user_id)+'_'+str(int(time.time()))+'.'+ext
    avatars_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'static', 'avatars')
    os.makedirs(avatars_dir, exist_ok=True)
    file.save(os.path.join(avatars_dir, filename))
    avatar_url = '/static/avatars/'+filename
    user.avatar = avatar_url
    try:
        db.session.commit()
        return jsonify({'success': True, 'avatar': avatar_url})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@api_bp.route('/game_list_for_select', methods=['GET'])
def game_list_for_select():
    """无需登录，返回所有游戏列表供下拉选择"""
    from models import AuthCode, PrivateGame
    result = []
    seen = set()
    # From auth_codes (对接码) - use game_name as key
    codes = AuthCode.query.all()
    for c in codes:
        key = c.game_name or c.auth_code
        if key not in seen:
            seen.add(key)
            result.append({'id': c.id, 'name': c.game_name or c.auth_code, 'appid': ''})
    # From private_games - use appid as key
    games = PrivateGame.query.all()
    for g in games:
        if g.appid not in seen:
            seen.add(g.appid)
            result.append({'id': g.id, 'name': g.name, 'appid': g.appid})
    return jsonify({'success': True, 'data': result})


@api_bp.route('/yyb_get_code', methods=['POST'])
def yyb_get_code():
    """通过yyb账号获取微信小程序code"""
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    data = request.get_json() if request.is_json else request.form.to_dict()
    if not data or not data.get('ref'):
        return jsonify({'success': False, 'message': '缺少参数 ref'})
    
    # 获取 app_id：优先从参数取，否则从对接码表查
    app_id = data.get('app_id', '')
    auth_code_id = data.get('auth_code_id', '')
    if not app_id and auth_code_id:
        from models import AuthCode
        ac = AuthCode.query.get(int(auth_code_id))
        if ac and ac.app_id:
            app_id = ac.app_id
    
    import requests
    try:
        resp = requests.post('http://127.0.0.1:8000/wxapp/getCode', json={
            'ref': str(data['ref']),
            'app_id': app_id
        }, timeout=30)
        j = resp.json()
        if j.get('code'):
            return jsonify({'success': True, 'code': j['code']})
        return jsonify({'success': False, 'message': j.get('message', '获取失败')})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@api_bp.route('/yyb_accounts/<int:account_id>/delete', methods=['POST'])
def yyb_delete_account(account_id):
    """删除yyb账号"""
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    try:
        # Call yyb-go to delete account
        resp = requests.post('http://127.0.0.1:8000/manage/deleteAccount', json={'id': account_id}, timeout=10)
        j = resp.json()
        if j.get('success') or j.get('code') == 0:
            return jsonify({'success': True, 'message': '已删除'})
        return jsonify({'success': False, 'message': j.get('msg', '删除失败')})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})




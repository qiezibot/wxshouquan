from flask import Blueprint, render_template, request, session, redirect, jsonify
from app_factory import db
from models import AuthSession
from datetime import datetime
import uuid
import requests

pages_bp = Blueprint('pages', __name__)


@pages_bp.route('/')
@pages_bp.route('/auth')
def auth_page():
    return render_template('auth.html')


@pages_bp.route('/dashboard')
def dashboard():
    return render_template('pages_remote/dashboard.html')


@pages_bp.route('/dashboard#')
def dashboard_hash():
    return redirect('/dashboard')


@pages_bp.route('/pages/fetch_code')
def fetch_code_page():
    return render_template('pages/fetch_code.html')


@pages_bp.route('/proxy_auth_page', methods=['GET'])
def proxy_auth_page():
    target_url = request.args.get('url', '')
    if not target_url:
        return '缺少url参数', 400
    return render_template('proxy_auth.html', target_url=target_url)


@pages_bp.route('/create_auth_session', methods=['POST'])
def create_auth_session():
    data = request.get_json()
    uuid_str = data.get('uuid', '')
    redirect_url = data.get('redirect_url', '')
    
    if not uuid_str:
        return jsonify({'success': False, 'message': '缺少uuid'})
    
    existing = AuthSession.query.filter_by(uuid=uuid_str).first()
    if not existing:
        from app_factory import db
        session = AuthSession(uuid=uuid_str, redirect_url=redirect_url, status='pending')
        db.session.add(session)
        db.session.commit()
    
    return jsonify({'success': True})


@pages_bp.route('/get_code_status', methods=['GET'])
def get_code_status():
    uuid_str = request.args.get('uuid', '')
    if not uuid_str:
        return jsonify({'status': 'error', 'message': '缺少uuid'})
    
    auth_session = AuthSession.query.filter_by(uuid=uuid_str).first()
    if not auth_session:
        return jsonify({'status': 'pending'})
    
    if auth_session.status == 'success':
        return jsonify({
            'status': 'success',
            'code': auth_session.code,
            'data': auth_session.data
        })
    elif auth_session.status == 'timeout':
        return jsonify({'status': 'timeout'})
    else:
        return jsonify({'status': 'pending'})


@pages_bp.route('/proxy_image', methods=['GET'])
def proxy_image():
    image_url = request.args.get('url', '')
    if not image_url:
        return '', 400
    
    try:
        resp = requests.get(image_url, timeout=10, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        from flask import make_response
        response = make_response(resp.content)
        response.headers['Content-Type'] = resp.headers.get('Content-Type', 'image/png')
        return response
    except:
        return '', 404


@pages_bp.route('/auth_qrcode', methods=['GET'])
def auth_qrcode():
    """Generate QR code for a WeChat auth URL."""
    url = request.args.get('url', '')
    if not url:
        return jsonify({'success': False, 'message': '缺少url参数'})
    
    try:
        from qrcode_utils import generate_qrcode_base64
        qr_data = generate_qrcode_base64(url)
        return jsonify({'success': True, 'qrcode': qr_data})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


# The iframe sub-pages - each is a separate HTML file
@pages_bp.route('/extract_appid')
def extract_appid():
    return render_template('pages_remote/extract_appid.html')


@pages_bp.route('/auth_codes')
def auth_codes_page():
    return render_template('pages_remote/auth_codes.html')


@pages_bp.route('/private_games')
def private_games_page():
    return render_template('pages_remote/private_games.html')


@pages_bp.route('/public_games')
def public_games_page():
    return render_template('pages_remote/public_games.html')


@pages_bp.route('/user_inventory')
def user_inventory_page():
    return render_template('pages_remote/user_inventory.html')


@pages_bp.route('/manual_code')
def manual_code_page():
    if 'user_id' not in session:
        return redirect('/auth')
    return render_template('pages/manual_code.html')


@pages_bp.route('/submit_game')
def submit_game_page():
    return render_template('pages_remote/submit_game.html')


@pages_bp.route('/profile')
def profile_page():
    return render_template('pages/profile.html')


@pages_bp.route('/users')
def users_page():
    return render_template('pages/users.html')


@pages_bp.route('/home')
def home_page():
    return render_template('pages/home.html')


@pages_bp.route('/cards')
def cards_page():
    return render_template('pages/cards.html')


@pages_bp.route('/test_accts')
def test_accts_page():
    return render_template('pages/test_accts.html')


@pages_bp.route('/yyb_accounts')
def yyb_accounts_page():
    from models import AuthCode, PrivateGame
    try:
        codes = AuthCode.query.all()
        result = []
        seen = set()
        for c in (codes or []):
            key = c.game_name or c.auth_code
            if key not in seen:
                seen.add(key)
                result.append({'id': c.id, 'name': c.game_name or c.auth_code, 'appid': ''})
        games = PrivateGame.query.all()
        for g in (games or []):
            key = g.appid or g.name
            if key not in seen:
                seen.add(key)
                result.append({'id': g.id, 'name': g.name, 'appid': g.appid})
        import json
        return render_template('pages/yyb_accounts.html', games_json=json.dumps(result, ensure_ascii=False))
    except Exception as e:
        return render_template('pages/yyb_accounts.html', games_json='[]')


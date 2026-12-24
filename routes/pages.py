from flask import Blueprint, render_template, request, session, redirect, jsonify, make_response
from app_factory import db
from models import AuthSession
from datetime import datetime
import uuid
import requests
import threading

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


WECHAT_MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
    "MicroMessenger/8.0.40(0x18002831) NetType/WIFI Language/zh_CN"
)


def _wx_qr_poll_worker(wx_uuid, _flask_app=None):
    """后台长轮询微信扫码结果，写入 AuthSession。
    wx_errcode: 408=未扫码(继续) 405=已扫码待确认 404=已确认(拿到code) 402=取消
    """
    import re as _re
    import time as _time
    app = _flask_app
    if app is None:
        try:
            from flask import current_app
            app = current_app._get_current_object()
        except Exception:
            return

    def _update(**kw):
        try:
            with app.app_context():
                row = AuthSession.query.filter_by(uuid=wx_uuid).first()
                if not row:
                    return
                for k, v in kw.items():
                    setattr(row, k, v)
                db.session.commit()
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass

    sess = requests.Session()
    sess.headers.update({"User-Agent": WECHAT_MOBILE_UA})
    deadline = _time.time() + 300  # 5 分钟超时

    _last_errcode = None
    while _time.time() < deadline:
        try:
            # 正确的扫码轮诡接口（padauth.js 给的）：
            #   https://long.open.weixin.qq.com/connect/l/qrconnect?uuid=<uuid>&f=url
            #   返回: window.wx_errcode=408;window.wx_redirecturl='...';window.wx_nickname=''
            #   405 = 已扫码确认，wx_redirecturl 里带 code
            lp = ("https://long.open.weixin.qq.com/connect/l/qrconnect?uuid=%s&f=url&_=%d"
                  % (wx_uuid, int(_time.time() * 1000)))
            r = sess.get(lp, timeout=45)
            txt = r.text
            m = _re.search(r"wx_errcode\s*=\s*(\d+)", txt)
            errcode = int(m.group(1)) if m else 0
            _nm = _re.search(r"wx_nickname\s*=\s*'([^']*)'", txt)
            wx_nickname = _nm.group(1) if _nm else ''

            # \u6bcf\u6b21\u72b6\u6001\u53d8\u5316\u90fd\u5b58\u4e0b\u539f\u6587（\u4ec5\u4f9b\u6392\u67e5，\u4e0d\u8986\u76d6 success）
            if errcode != _last_errcode:
                _last_errcode = errcode
                try:
                    with app.app_context():
                        row = AuthSession.query.filter_by(uuid=wx_uuid).first()
                        if row and not row.code:
                            row.data = ("EC%d|%s" % (errcode, txt[:400]))
                            db.session.commit()
                except Exception:
                    try:
                        db.session.rollback()
                    except Exception:
                        pass
            if errcode == 666:
                # \u5df2\u626b\u7801/\u5df2\u6d88\u8017\u7684\u4e8c\u7ef4\u7801
                _update(status="timeout")
                return
            if errcode == 405:
                # 已扫码确认：从 wx_redirecturl 里拿 code
                _rm = _re.search(r"wx_redirecturl\s*=\s*'([^']*)'", txt)
                redirect_url = _rm.group(1) if _rm else ''
                _update(status="success", code=redirect_url, data=(wx_nickname + "|" + redirect_url))
                return
            if errcode == 404:
                cm = _re.search(r"wx_code\s*=\s*['\"]([^'\"]*)['\"]", txt)
                wx_code = cm.group(1) if cm else ""
                raw_txt = txt[:500]
                if not wx_code:
                    # 微信返回 404 但 wx_code 抽不到 -> 先存原文供排查，继续轮询（下一次可能有值）
                    _update(status="pending", data="RAW:" + raw_txt)
                    _time.sleep(0.5)
                    continue
                _update(
                    status="success",
                    code="https://open.weixin.qq.com/connect/oauth2/authorize?code=%s&state=wx_qr" % wx_code,
                    data=wx_code,
                )
                return
            if errcode == 402:
                _update(status="timeout")
                return
            if errcode == 405:
                # 已扫码待确认 -> 继续轮询
                continue
            # 408 / 其他: 稍等再试
            _time.sleep(0.2)
        except Exception:
            _time.sleep(0.5)
    _update(status="timeout")


@pages_bp.route('/proxy_auth_page', methods=['GET'])
def proxy_auth_page():
    """服务端代理微信 qrconnect 页面。
    普通浏览器直连微信会报“你使用的浏览器暂不支持微信登录”，
    必须用微信 UA 代理。拿到页面后注入 extracted_uuid 供上层 iframe 读取。
    """
    target_url = request.args.get('url', '')
    if not target_url:
        return '缺少url参数', 400

    import re as _re

    try:
        r = requests.get(target_url, timeout=20, headers={
            "User-Agent": WECHAT_MOBILE_UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://open.weixin.qq.com/",
        })
        html = r.content
        try:
            txt = html.decode("utf-8")
        except Exception:
            txt = html.decode("gbk", "ignore")
    except Exception as e:
        return ('无法访问微信授权页面: %s' % e), 502

    m = _re.search(r'uuid\s*:\s*"([^"]+)"', txt)
    wx_uuid = m.group(1) if m else ''
    nm = _re.search(r'<strong class="auth_nickname">([^<]*)</strong>', txt)
    game_name = nm.group(1) if nm else ''
    pm = _re.search(r'bundleid=([^&]+)', target_url)
    pkg = pm.group(1) if pm else ''

    if wx_uuid:
        try:
            if not AuthSession.query.filter_by(uuid=wx_uuid).first():
                row = AuthSession(uuid=wx_uuid, status='pending', data=wx_uuid)
                db.session.add(row)
                db.session.commit()
                try:
                    from flask import current_app as _ca
                    _app_obj = _ca._get_current_object()
                except Exception:
                    _app_obj = None
                t = threading.Thread(target=_wx_qr_poll_worker, args=(wx_uuid, _app_obj), daemon=True)
                t.start()
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass

    inject = ('\n<script>\n'
              'var extracted_uuid = "%s";\n'
              'var extracted_game_name = "%s";\n'
              'var extracted_package_name = "%s";\n'
              '</script>\n' % (wx_uuid, game_name.replace('"', '\\"'), pkg))
    if '</body>' in txt.lower():
        idx = txt.lower().rfind('</body>')
        txt = txt[:idx] + inject + txt[idx:]
    else:
        txt += inject

    resp = make_response(txt)
    resp.headers['Content-Type'] = 'text/html; charset=utf-8'
    resp.headers['Cache-Control'] = 'no-store'
    return resp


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
        _payload = {
            'status': 'success',
            'code': auth_session.code,
            'data': auth_session.data
        }
        # 只给第一个轮询者返回成功；后续轮询回 consumed，防止前端重复保存库存
        try:
            from app_factory import db
            auth_session.status = 'consumed'
            db.session.commit()
        except Exception:
            pass
        return jsonify(_payload)
    if auth_session.status == 'consumed':
        return jsonify({'status': 'consumed'})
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


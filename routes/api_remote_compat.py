# -*- coding: utf-8 -*-
"""兼容层：给 templates/pages_remote 那套新后台补齐缺失接口。

新内页(pages_remote/*)会调用下面这些接口，原 api.py 里没有：
  /api/current_user                      -> 当前登录用户信息
  /api/game_statistics                   -> 公有游戏统计
  /api/submitted_games/statistics        -> 用户提交游戏统计
  /api/apk_uploads                       -> 提取 AppID 上传记录列表
  /api/apk_uploads/<id> (DELETE)         -> 删除上传记录
  /api/apk_uploads/batch_delete          -> 批量删除
  /api/apk_uploads/clear_all             -> 清空
  /api/extract_game_name                 -> 从 APK 提取游戏名(简易)
  /api/upload_apk                        -> 上传 APK (记录占位)
  /api/add_appid_to_private              -> 提取结果一键转私有游戏
  /api/auth_codes/refresh_inventory      -> 刷新对接码库存计数
  /api/user_inventory/<id> (DELETE)      -> 删除一条库存
  /api/user_inventory/batch (DELETE)     -> 按筛选批量删除库存
  /api/verify_card_validity (GET)        -> 兼容新页 GET 调用
  /api/submitted_games (GET/POST)        -> 用户提交游戏列表/新增
  /api/submitted_games/<id> (GET/PUT/DELETE)
  /api/submitted_games/<id>/status (PUT)
  /api/private_games/add_from_public/<id> -> 从公有游戏添加到自己私有
"""
from flask import Blueprint, request, jsonify, session
from app_factory import db
from models import (AuthCode, PrivateGame, PublicGame, GameSubmit,
                    Inventory, User, Card)
from datetime import datetime
import random
import string
import os

remote_bp = Blueprint('api_remote', __name__)

# 上传记录临时表(非持久化，容器重启即丢，仅用于"提取AppID"页面展示)
# 用数据库里没有对应表，故内存 dict 保存；key = id
_apk_uploads = {}
_apk_uploads_seq = [0]


def _uid():
    return session.get('user_id')


def _email():
    return session.get('email', '')


def _is_admin():
    uid = session.get('user_id')
    if not uid:
        return False
    u = User.query.get(uid)
    return bool(u and u.is_admin)


# --------------------------------------------------------------------------
# 当前用户
# --------------------------------------------------------------------------
@remote_bp.route('/current_user', methods=['GET'])
def current_user():
    uid = _uid()
    if not uid:
        return jsonify({'success': False, 'message': '未登录'}), 401
    u = User.query.get(uid)
    if not u:
        return jsonify({'success': False, 'message': '用户不存在'}), 401
    card = Card.query.filter_by(user_id=uid).order_by(Card.id.desc()).first()
    return jsonify({
        'success': True,
        'data': {
            'id': u.id,
            'email': u.email,
            'is_admin': bool(u.is_admin),
            'nickname': u.nickname or '',
            'avatar': u.avatar or '',
            'card': card.card_key if card else '',
            'expires_at': card.expires_at.strftime('%Y-%m-%d %H:%M:%S') if card and card.expires_at else '',
        }
    })


# --------------------------------------------------------------------------
# 统计
# --------------------------------------------------------------------------
@remote_bp.route('/game_statistics', methods=['GET'])
def game_statistics():
    total_public = PublicGame.query.count()
    total_private = PrivateGame.query.count()
    total_submits = GameSubmit.query.count()
    pending = GameSubmit.query.filter_by(status='pending').count()
    return jsonify({
        'success': True,
        'data': {
            'total_games': total_public,
            'public_games': total_public,
            'private_games': total_private,
            'total_submitted': total_submits,
            'pending_submitted': pending,
            'pending_count': pending,
            'processed_count': total_submits - pending,
        }
    })


# --------------------------------------------------------------------------
# 用户提交游戏
# --------------------------------------------------------------------------
@remote_bp.route('/submitted_games', methods=['GET', 'POST'])
def submitted_games():
    uid = _uid()
    if not uid:
        return jsonify({'success': False, 'message': '未登录'}), 401

    if request.method == 'POST':
        data = request.get_json() or {}
        name = (data.get('game_name') or '').strip()
        if not name:
            return jsonify({'success': False, 'message': '请填写游戏名称'})
        gs = GameSubmit(
            game_name=name,
            description=data.get('description', '') or '',
            download_url=data.get('download_url', '') or '',
            user_email=_email(),
            status='pending',
        )
        db.session.add(gs)
        db.session.commit()
        return jsonify({'success': True, 'message': '提交成功', 'id': gs.id})

    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = (request.args.get('search') or '').strip()

    query = GameSubmit.query
    if not _is_admin():
        query = query.filter_by(user_email=_email())
    if search:
        query = query.filter(GameSubmit.game_name.ilike('%' + search + '%'))

    total = query.count()
    pages = (total + per_page - 1) // per_page if per_page else 1
    items = query.order_by(GameSubmit.id.desc()).offset((page - 1) * per_page).limit(per_page).all()

    return jsonify({
        'success': True,
        'data': [{
            'id': g.id,
            'game_name': g.game_name,
            'description': g.description or '',
            'download_url': g.download_url or '',
            'user_email': g.user_email,
            'status': g.status or 'pending',
            'created_time': g.created_at.strftime('%Y-%m-%d %H:%M:%S') if g.created_at else '',
        } for g in items],
        'pagination': {'page': page, 'pages': pages, 'per_page': per_page, 'total': total}
    })


@remote_bp.route('/submitted_games/statistics', methods=['GET'])
def submitted_games_statistics():
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    query = GameSubmit.query
    if not _is_admin():
        query = query.filter_by(user_email=_email())
    total = query.count()
    pending = query.filter_by(status='pending').count()
    return jsonify({
        'success': True,
        'data': {
            'total_submitted': total,
            'pending_count': pending,
            'processed_count': total - pending,
        }
    })


@remote_bp.route('/submitted_games/<int:gid>', methods=['GET', 'PUT', 'DELETE'])
def submitted_game_item(gid):
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    g = GameSubmit.query.get(gid)
    if not g:
        return jsonify({'success': False, 'message': '记录不存在'})
    if not _is_admin() and g.user_email != _email():
        return jsonify({'success': False, 'message': '无权操作'}), 403

    if request.method == 'GET':
        return jsonify({'success': True, 'data': {
            'id': g.id, 'game_name': g.game_name, 'description': g.description or '',
            'download_url': g.download_url or '', 'user_email': g.user_email,
            'status': g.status,
            'created_time': g.created_at.strftime('%Y-%m-%d %H:%M:%S') if g.created_at else '',
        }})
    if request.method == 'PUT':
        data = request.get_json() or {}
        if data.get('game_name'):
            g.game_name = data['game_name'].strip()
        if data.get('download_url') is not None:
            g.download_url = data.get('download_url', '')
        if data.get('description') is not None:
            g.description = data.get('description', '')
        if data.get('status'):
            g.status = data['status']
        db.session.commit()
        return jsonify({'success': True, 'message': '更新成功'})
    # DELETE
    db.session.delete(g)
    db.session.commit()
    return jsonify({'success': True, 'message': '已删除'})


@remote_bp.route('/submitted_games/<int:gid>/status', methods=['PUT'])
def submitted_game_status(gid):
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    if not _is_admin():
        return jsonify({'success': False, 'message': '仅管理员可操作'}), 403
    g = GameSubmit.query.get(gid)
    if not g:
        return jsonify({'success': False, 'message': '记录不存在'})
    data = request.get_json() or {}
    g.status = data.get('status', 'processed')
    db.session.commit()
    return jsonify({'success': True, 'message': '状态已更新'})


# --------------------------------------------------------------------------
# 提取 AppID (APK 上传)
# --------------------------------------------------------------------------
@remote_bp.route('/apk_uploads', methods=['GET'])
def apk_uploads():
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    # 只返回当前用户自己的
    mine = [v for v in _apk_uploads.values() if v.get('user_email') == _email()]
    mine.sort(key=lambda x: x['id'], reverse=True)
    total = len(mine)
    pages = (total + per_page - 1) // per_page if per_page else 1
    start = (page - 1) * per_page
    return jsonify({
        'success': True,
        'data': mine[start:start + per_page],
        'pagination': {'page': page, 'pages': pages, 'per_page': per_page, 'total': total}
    })


@remote_bp.route('/apk_uploads/<int:aid>', methods=['DELETE'])
def apk_upload_item(aid):
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    rec = _apk_uploads.get(aid)
    if not rec:
        return jsonify({'success': False, 'message': '记录不存在'})
    if rec.get('user_email') != _email() and not _is_admin():
        return jsonify({'success': False, 'message': '无权操作'}), 403
    _apk_uploads.pop(aid, None)
    return jsonify({'success': True, 'message': '已删除'})


@remote_bp.route('/apk_uploads/batch_delete', methods=['POST'])
def apk_uploads_batch_delete():
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    data = request.get_json() or {}
    ids = data.get('ids', []) or []
    n = 0
    for i in ids:
        rec = _apk_uploads.get(i)
        if rec and (rec.get('user_email') == _email() or _is_admin()):
            _apk_uploads.pop(i, None)
            n += 1
    return jsonify({'success': True, 'deleted_count': n, 'message': f'已删除 {n} 条'})


@remote_bp.route('/apk_uploads/clear_all', methods=['POST'])
def apk_uploads_clear_all():
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    if not _is_admin():
        return jsonify({'success': False, 'message': '仅管理员可操作'}), 403
    _apk_uploads.clear()
    _apk_uploads_seq[0] = 0
    return jsonify({'success': True, 'message': '已清空'})


@remote_bp.route('/upload_apk', methods=['POST'])
def upload_apk():
    """上传 APK，解析包名/AppID 占位。这里只记录文件名大小，不真正解析。"""
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    f = request.files.get('file')
    if not f:
        return jsonify({'success': False, 'message': '没有收到文件'})
    filename = f.filename or 'unnamed.apk'
    size = 0
    try:
        f.stream.seek(0, 2)
        size = f.stream.tell()
        f.stream.seek(0)
    except Exception:
        pass
    _apk_uploads_seq[0] += 1
    aid = _apk_uploads_seq[0]
    rec = {
        'id': aid,
        'filename': filename,
        'file_size': size,
        'game_name': os.path.splitext(filename)[0],
        'appid': '',
        'package_name': '',
        'status': 'psuccess',
        'result_found': False,
        'user_email': _email(),
        'created_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }
    _apk_uploads[aid] = rec
    return jsonify({'success': True, 'message': '上传成功', 'data': rec})


@remote_bp.route('/extract_game_name', methods=['POST'])
def extract_game_name():
    """从已上传记录里按 id 取游戏名（新页"提取"按钮）"""
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    data = request.get_json() or {}
    aid = data.get('id') or data.get('upload_id')
    rec = _apk_uploads.get(aid) if aid else None
    if not rec:
        return jsonify({'success': False, 'message': '记录不存在'})
    return jsonify({'success': True, 'data': {'game_name': rec.get('game_name', '')}})


@remote_bp.route('/add_appid_to_private', methods=['POST'])
def add_appid_to_private():
    """把提取结果加到私有游戏"""
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    data = request.get_json() or {}
    name = (data.get('name') or data.get('game_name') or '').strip()
    appid = (data.get('appid') or '').strip()
    package_name = (data.get('package_name') or '').strip()
    if not (name and appid and package_name):
        return jsonify({'success': False, 'message': '缺少参数（游戏名/AppID/包名）'})
    exists = PrivateGame.query.filter_by(appid=appid, user_email=_email()).first()
    if exists:
        return jsonify({'success': False, 'message': '此AppID已存在'})
    g = PrivateGame(
        name=name, appid=appid, package_name=package_name,
        api_url=data.get('api_url', '') or '',
        icon_url=data.get('icon_url', '') or '',
        user_email=_email(),
    )
    db.session.add(g)
    db.session.commit()
    return jsonify({'success': True, 'message': '已添加到私有游戏', 'id': g.id})


# --------------------------------------------------------------------------
# 对接码 / 库存
# --------------------------------------------------------------------------
@remote_bp.route('/auth_codes/refresh_inventory', methods=['GET', 'POST'])
def refresh_inventory():
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    codes = AuthCode.query.filter_by(user_email=_email()).all()
    n = 0
    for c in codes:
        cnt = Inventory.query.filter_by(auth_code=c.auth_code).count()
        if c.inventory_count != cnt:
            c.inventory_count = cnt
            n += 1
    db.session.commit()
    return jsonify({'success': True, 'message': f'已刷新 {n} 条', 'updated': n})


@remote_bp.route('/user_inventory/<int:iid>', methods=['DELETE'])
def user_inventory_item(iid):
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    item = Inventory.query.get(iid)
    if not item:
        return jsonify({'success': False, 'message': '记录不存在'})
    if item.user_email != _email() and not _is_admin():
        return jsonify({'success': False, 'message': '无权操作'}), 403
    db.session.delete(item)
    db.session.commit()
    return jsonify({'success': True, 'message': '已删除'})


@remote_bp.route('/user_inventory/batch', methods=['DELETE'])
def user_inventory_batch_delete():
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    search = (request.args.get('search') or '').strip()
    auth_code = (request.args.get('auth_code') or '').strip()
    query = Inventory.query
    if not _is_admin():
        query = query.filter_by(user_email=_email())
    if auth_code:
        query = query.filter_by(auth_code=auth_code)
    if search:
        query = query.filter(Inventory.game_name.ilike('%' + search + '%'))
    items = query.all()
    n = len(items)
    for it in items:
        db.session.delete(it)
    db.session.commit()
    return jsonify({'success': True, 'deleted_count': n})


# --------------------------------------------------------------------------
# 兼容 GET 的 verify_card_validity (原 api.py 只有 POST)
# --------------------------------------------------------------------------
@remote_bp.route('/verify_card_validity', methods=['GET'])
def verify_card_validity_get():
    card_key = request.args.get('card') or request.args.get('card_key') or ''
    if not card_key:
        return jsonify({'success': False, 'valid': False, 'message': '缺少卡密参数'})
    card = Card.query.filter_by(card_key=card_key).first()
    if not card:
        return jsonify({'success': False, 'valid': False, 'message': '卡密不存在'})
    valid = bool(card.expires_at and card.expires_at > datetime.now())
    return jsonify({
        'success': True, 'valid': valid,
        'expires_at': card.expires_at.strftime('%Y-%m-%d %H:%M:%S') if card.expires_at else '',
    })


# --------------------------------------------------------------------------
# 公有游戏 -> 私有游戏
# --------------------------------------------------------------------------
@remote_bp.route('/private_games/add_from_public/<int:pgid>', methods=['POST'])
def add_from_public(pgid):
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    pg = PublicGame.query.get(pgid)
    if not pg:
        return jsonify({'success': False, 'message': '公有游戏不存在'})
    exists = PrivateGame.query.filter_by(appid=pg.appid, user_email=_email()).first()
    if exists:
        return jsonify({'success': False, 'message': '该游戏已在你的私有列表中'})
    g = PrivateGame(
        name=pg.name, appid=pg.appid, package_name=pg.package_name,
        api_url=pg.api_url or '', icon_url=pg.icon_url or '',
        user_email=_email(),
    )
    db.session.add(g)
    db.session.commit()
    return jsonify({'success': True, 'message': '已添加到私有游戏', 'id': g.id})


# 管理员登录时 session 里的 card_key 是空，老 /api/card_status 会返回"卡密不存在"，
# 导致新首页顶部卡密/到期时间是空的。这里做一个兜底：
# 管理员 -> 取他名下任意一张有效卡；普通用户 -> 取 session 里的卡。


# --------------------------------------------------------------------------
# 兼容 RESTful DELETE /api/private_games/<id>  (新内页 private_games.html 用的是这个)
# 后端原来只有 /private_games/<id>/delete，导致点删除 404ã
# --------------------------------------------------------------------------
@remote_bp.route('/private_games/<int:game_id>', methods=['DELETE', 'POST'])
def delete_private_game_rest(game_id):
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    game = PrivateGame.query.get(game_id)
    if not game:
        return jsonify({'success': False, 'message': '游戏不存在'}), 404
    try:
        db.session.delete(game)
        db.session.commit()
        return jsonify({'success': True, 'message': '已删除'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@remote_bp.route('/private_games/<int:game_id>', methods=['PUT', 'PATCH'])
def update_private_game_rest(game_id):
    if not _uid():
        return jsonify({'success': False, 'message': '未登录'}), 401
    game = PrivateGame.query.get(game_id)
    if not game:
        return jsonify({'success': False, 'message': '游戏不存在'}), 404
    data = request.get_json(silent=True) or request.form.to_dict() or {}
    for k in ('name', 'appid', 'package_name', 'api_url', 'icon_url'):
        if k in data and data[k] is not None:
            setattr(game, k, data[k])
    db.session.commit()
    return jsonify({'success': True, 'message': '更新成功'})

@remote_bp.route('/debug_auth_sessions', methods=['GET'])
def debug_auth_sessions():
    """仅管理员：回看最近的 AuthSession（排查扫码 code 用）"""
    if not _is_admin():
        return jsonify({'success': False, 'message': '未授权'}), 403
    from models import AuthSession
    from app_factory import db
    rows = AuthSession.query.order_by(AuthSession.id.desc()).limit(20).all()
    out = []
    for r in rows:
        out.append({
            'id': r.id,
            'uuid': r.uuid,
            'status': r.status,
            'code': r.code,
            'data': r.data,
            'updated_at': str(r.updated_at) if getattr(r, 'updated_at', None) else None,
        })
    return jsonify({'success': True, 'data': out})

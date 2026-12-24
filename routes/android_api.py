from flask import Blueprint, request, jsonify
from app_factory import db
from models import Inventory
from datetime import datetime
import urllib.request, json, logging

android_bp = Blueprint('android_api', __name__)
log = logging.getLogger('werkzeug')


@android_bp.route('/user_inventory', methods=['GET'])
def android_user_inventory():
    auth_code = request.args.get('auth_code', '')
    if not auth_code or auth_code == 'null':
        return jsonify({'success': False, 'message': '缺少参数'})

    items = Inventory.query.filter_by(auth_code=auth_code, is_used=False).order_by(Inventory.id.desc()).all()

    result = []
    for i in items:
        result.append({
            'id': i.id,
            'game_name': i.game_name,
            'game_icon': i.game_icon,
            'return_code': i.return_code,
            'appid': i.appid,
            'package_name': i.package_name
        })

    return jsonify({'success': True, 'data': result})


@android_bp.route('/used_inventory', methods=['GET'])
def android_used_inventory():
    auth_code = request.args.get('auth_code', '')
    if not auth_code or auth_code == 'null':
        return jsonify({'success': False, 'message': '缺少参数'})

    items = Inventory.query.filter_by(auth_code=auth_code, is_used=True).order_by(Inventory.id.desc()).all()

    return jsonify({
        'success': True,
        'data': [{
            'id': i.id,
            'game_name': i.game_name,
            'return_code': i.return_code,
            'used_time': i.created_at.strftime('%Y-%m-%d %H:%M:%S')
        } for i in items]
    })


@android_bp.route('/delete_inventory', methods=['GET'])
def android_delete_inventory():
    item_id = request.args.get('id', type=int)
    if not item_id:
        return jsonify({'success': False, 'message': '缺少参数'})

    item = Inventory.query.get(item_id)
    if not item:
        return jsonify({'success': False, 'message': '记录不存在'})

    db.session.delete(item)
    db.session.commit()

    return jsonify({'success': True, 'message': '已删除'})


@android_bp.route('/mark_used', methods=['GET', 'POST'])
def mark_used():
    item_id = request.args.get('id', type=int)
    log.info(f"mark_used called: id={item_id}, full_url={request.url}")

    if not item_id:
        return jsonify({'success': False, 'message': '缺少参数'})

    item = Inventory.query.get(item_id)
    if not item:
        return jsonify({'success': False, 'message': '记录不存在'})

    item.is_used = True
    item.used_time = datetime.now()
    db.session.commit()
    log.info(f"mark_used: item id={item_id} used successfully")

    return jsonify({'success': True, 'message': '已标记使用'})

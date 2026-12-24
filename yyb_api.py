@api_bp.route('/fetch_code_yyb', methods=['POST'])
def fetch_code_yyb():
    user_id = login_required()
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'}), 401
    from models import Inventory, PrivateGame, PublicGame
    data = request.get_json()
    if not data or not data.get('auth_code_id'):
        return jsonify({'success': False, 'message': '请提供对接码ID'})
    auth_code_id = data['auth_code_id']
    game_name = data.get('game_name', '')

    # Find game appid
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
        return jsonify({'success': False, 'message': '未找到游戏 ' + game_name})

    # Call yyb-go to get code
    import requests as http_requests
    YYB_URL = 'https://function-bun-exquisite-nourishment.up.railway.app'
    try:
        # Check yyb health
        try:
            h = http_requests.get(YYB_URL + '/health', timeout=10)
            if h.status_code != 200:
                return jsonify({'success': False, 'message': 'yyb服务未启动 (状态码: ' + str(h.status_code) + ')'})
        except Exception:
            return jsonify({'success': False, 'message': 'yyb服务未启动，请稍后再试'})

        # Get code from yyb
        ref_openid = data.get('ref', 'owNAX6nGkH-6xCpCHh-AjAGzfuok')
        r = http_requests.post(YYB_URL + '/wxapp/getCode', json={
            'ref': ref_openid,
            'app_id': appid
        }, timeout=20)
        result = r.json()
        if result.get('errMsg') == 'login:ok' and result.get('code'):
            code = result['code']
            return_code = appid + '://oauth?code=' + code + '&state=yyb_fetch'
            from models import AuthCode
            ac = AuthCode.query.get(auth_code_id)
            if not ac:
                return jsonify({'success': False, 'message': '对接码不存在'})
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
                user_note='通过yyb获取_code',
                created_at=datetime.now()
            )
            db.session.add(inv)
            db.session.commit()
            return jsonify({
                'success': True,
                'message': '已通过yyb获取code并写入库存',
                'code': code,
                'inventory_id': inv.id
            })
        else:
            return jsonify({'success': False, 'message': 'yyb获取code失败: ' + json_module.dumps(result, ensure_ascii=False)})
    except Exception as e:
        return jsonify({'success': False, 'message': 'yyb调用异常: ' + str(e)})

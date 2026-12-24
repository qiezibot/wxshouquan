from flask import Blueprint, render_template

yyb_bp = Blueprint('yyb', __name__)

@yyb_bp.route('/yyb_accounts')
def yyb_accounts_page():
    # Forward to pages blueprint's version with game list data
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

"""API endpoint: return the game list in the same format as q.willh.cn."""
from flask import jsonify
from models import PrivateGame
from app_factory import db

def register_game_list_api(app):
    """Register game list API endpoint matching the original APK format."""
    
    @app.route('/api/game_list.json')
    def game_list_json():
        """Return game list in the format expected by the Android APK."""
        games = PrivateGame.query.all()
        game_list = []
        for g in games:
            game_list.append({
                "name": g.name,
                "py": "",  # pinyin abbreviation
                "appId": g.appid,
                "bundleId": g.package_name,
                "pkg": "",
                "cls": "",
                "help": "",
                "icon": g.icon_url or ""
            })
        
        result = {
            "version": 1,
            "helpList": [
                "1.打开要登录的应用，注销当前登录。",
                "2.切换到扫码APP，出现二维码后点击分享给对方。",
                "3.在扫码APP内等待对方扫码授权就可以自动跳转并登录应用。"
            ],
            "game": game_list
        }
        return jsonify(result)

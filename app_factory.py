import os
from flask import Flask
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_session import Session
import config

db = SQLAlchemy()
sess = Session()

def create_app():
    app = Flask(__name__)
    app.config.from_object(config)
    app.config['SECRET_KEY'] = config.SECRET_KEY
    # Railway 上本地文件系统不持久:
    #   - SESSION_TYPE 必须用 flask_session 认识的值 (filesystem/redis/...)
    #   - 用 SESSION_TYPE=null 会报 "Unrecognized value"，所以 Railway 环境直接跳过 flask_session，
    #     用 Flask 内置的 signed-cookie session（SECRET_KEY 已给）
    use_filesystem_session = not os.environ.get('RAILWAY_ENVIRONMENT')
    app.config['SESSION_PERMANENT'] = True
    app.config['PERMANENT_SESSION_LIFETIME'] = 86400 * 7  # 7 days
    app.config['SESSION_FILE_DIR'] = './flask_session'
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['SESSION_COOKIE_PATH'] = '/'
    CORS(app, supports_credentials=True)

    db.init_app(app)
    if use_filesystem_session:
        app.config['SESSION_TYPE'] = 'filesystem'
        sess.init_app(app)

    with app.app_context():
        from models import User, Card, AuthCode, PrivateGame, PublicGame, GameSubmit, Inventory, AuthSession
        db.create_all()

    # Register blueprints
    from routes.auth import auth_bp
    from routes.api import api_bp
    from routes.android_api import android_bp
    from routes.pages import pages_bp
    from routes.game_list_api import register_game_list_api
    from routes.yyb import yyb_bp
    from routes.api_remote_compat import remote_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(yyb_bp)
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(remote_bp, url_prefix='/api')
    app.register_blueprint(android_bp, url_prefix='/api/android')
    app.register_blueprint(pages_bp)

    # Register APK-compatible game list API
    register_game_list_api(app)

    return app

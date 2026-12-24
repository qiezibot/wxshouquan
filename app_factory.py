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
        # 轻量补列：老库(auth_sessions 等)缺列时自动 ALTER TABLE 补上
        try:
            _ensure_schema_columns(db)
        except Exception as _e:
            print("[ensure_schema_columns] warn:", _e)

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

def _ensure_schema_columns(database_ext):
    """简易动态补列：模型里有但表里缺的列自动 ALTER TABLE 补上。
    只处理比较安全的类型（TEXT/INTEGER），并重要的字段只能加可空列。
    """
    from sqlalchemy import inspect, text

    insp = inspect(database_ext.engine)
    try:
        model_mods = __import__("models")
    except Exception:
        return

    for cls_name in ("AuthSession", "User", "Card", "AuthCode", "PrivateGame",
                     "PublicGame", "GameSubmit", "Inventory"):
        cls = getattr(model_mods, cls_name, None)
        if cls is None or not hasattr(cls, "__tablename__"):
            continue
        tbl = cls.__tablename__
        try:
            actual = {c["name"] for c in insp.get_columns(tbl)}
        except Exception:
            continue
        for col in cls.__table__.columns:
            if col.name in actual:
                continue
            coltype = col.type
            tname = type(coltype).__name__.upper()
            if "TEXT" in tname or "STRING" in tname or "VARCHAR" in tname:
                ddl = "ALTER TABLE %s ADD COLUMN %s TEXT" % (tbl, col.name)
            elif "INTEGER" in tname or "INT" in tname:
                ddl = "ALTER TABLE %s ADD COLUMN %s INTEGER" % (tbl, col.name)
            elif "DATETIME" in tname or "TIMESTAMP" in tname:
                ddl = "ALTER TABLE %s ADD COLUMN %s TIMESTAMP" % (tbl, col.name)
            elif "BOOLEAN" in tname:
                ddl = "ALTER TABLE %s ADD COLUMN %s BOOLEAN" % (tbl, col.name)
            else:
                continue
            try:
                database_ext.session.execute(text(ddl))
                database_ext.session.commit()
                print("[ensure_schema_columns] added %s.%s" % (tbl, col.name))
            except Exception as e:
                try:
                    database_ext.session.rollback()
                except Exception:
                    pass
                print("[ensure_schema_columns] fail %s.%s: %s" % (tbl, col.name, e))

import os
import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Railway / local 兼容：优先读环境变量
SECRET_KEY = os.environ.get('SECRET_KEY', 'wechat-auth-platform-secret-key-change-in-production')

# 数据库：有 DATABASE_URL 用 Postgres，否则本地 SQLite
_db_url = os.environ.get('DATABASE_URL', '')
if _db_url:
    # 老版本 Railway 给的是 postgres://，SQLAlchemy 需要 postgresql://
    if _db_url.startswith('postgres://'):
        _db_url = _db_url.replace('postgres://', 'postgresql://', 1)
    # SQLAlchemy 2.x + 只装了 psycopg2-binary 时必须指明驱动，否则它去找 psycopg(v3)
    if _db_url.startswith('postgresql://'):
        _db_url = 'postgresql+psycopg2://' + _db_url[len('postgresql://'):]
    SQLALCHEMY_DATABASE_URI = _db_url
else:
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'database.db')

SQLALCHEMY_TRACK_MODIFICATIONS = False

CARD_EXPIRY_DAYS = 30
POLL_TIMEOUT_SECONDS = 120
POLL_INTERVAL_SECONDS = 0.5

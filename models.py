from app_factory import db
from datetime import datetime, timedelta
import hashlib
import uuid
import random
import config


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    is_admin = db.Column(db.Boolean, default=False)
    nickname = db.Column(db.String(120))
    avatar = db.Column(db.String(512))
    cards = db.relationship('Card', backref='user', lazy=True)

    def set_password(self, password):
        self.password = hashlib.sha256(password.encode()).hexdigest()

    def check_password(self, password):
        return self.password == hashlib.sha256(password.encode()).hexdigest()


class Card(db.Model):
    __tablename__ = 'cards'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    card_key = db.Column(db.String(32), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    machine_code = db.Column(db.String(128), nullable=True)
    is_active = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    activated_at = db.Column(db.DateTime, nullable=True)
    expires_at = db.Column(db.DateTime, nullable=True)

    @staticmethod
    def generate_card_key():
        return ''.join(random.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ', k=10))


class AuthCode(db.Model):
    __tablename__ = 'auth_codes'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    auth_code = db.Column(db.String(64), unique=True, nullable=False)
    user_email = db.Column(db.String(120), nullable=False)
    user_note = db.Column(db.String(256), nullable=True)
    inventory_count = db.Column(db.Integer, default=0)
    status = db.Column(db.String(16), default='active')
    game_name = db.Column(db.String(128), default='')
    created_at = db.Column(db.DateTime, default=datetime.now)


class PrivateGame(db.Model):
    __tablename__ = 'private_games'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(120), nullable=False)
    appid = db.Column(db.String(64), nullable=False)
    package_name = db.Column(db.String(120), nullable=False)
    api_url = db.Column(db.String(512), nullable=False)
    icon_url = db.Column(db.String(512), default='')
    user_email = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)


class PublicGame(db.Model):
    __tablename__ = 'public_games'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(120), nullable=False)
    appid = db.Column(db.String(64), nullable=False)
    package_name = db.Column(db.String(120), nullable=False)
    api_url = db.Column(db.String(512), nullable=False)
    icon_url = db.Column(db.String(512), default='')
    created_at = db.Column(db.DateTime, default=datetime.now)


class GameSubmit(db.Model):
    __tablename__ = 'game_submits'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    game_name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, default='')
    download_url = db.Column(db.String(512), default='')
    user_email = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(32), default='pending')  # pending, processed, rejected
    created_at = db.Column(db.DateTime, default=datetime.now)


class Inventory(db.Model):
    __tablename__ = 'inventories'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    auth_code_id = db.Column(db.Integer, nullable=False)
    auth_code = db.Column(db.String(64), nullable=False)
    user_email = db.Column(db.String(120), nullable=False)
    game_name = db.Column(db.String(120), default='')
    game_icon = db.Column(db.String(512), default='')
    appid = db.Column(db.String(64), default='')
    package_name = db.Column(db.String(120), default='')
    return_code = db.Column(db.Text, default='')
    user_note = db.Column(db.String(256), default='')
    is_used = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.now)


class AuthSession(db.Model):
    __tablename__ = 'auth_sessions'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    uuid = db.Column(db.String(64), unique=True, nullable=False)
    auth_code_id = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(32), default='pending')  # pending, success, timeout
    code = db.Column(db.Text, nullable=True)
    data = db.Column(db.Text, nullable=True)
    redirect_url = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

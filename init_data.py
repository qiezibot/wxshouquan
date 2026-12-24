from app_factory import create_app, db
from models import Card, User
from datetime import datetime, timedelta
import hashlib

app = create_app()
with app.app_context():
    # 删除之前可能错误的记录
    user = User.query.filter_by(email='test@email.cn').first()
    if user:
        db.session.delete(user)
        db.session.commit()
        print('删除旧用户')

    # 用 models 里的 set_password 正确创建
    user = User(email='test@email.cn')
    # 必须使用 models.User.set_password，它用 sha256
    user.password = hashlib.sha256('123456'.encode()).hexdigest()
    db.session.add(user)
    db.session.commit()
    print('[OK] 创建用户: test@email.cn / 123456')

    card = Card.query.filter_by(card_key='TEST1234567').first()
    if not card:
        card = Card(
            card_key='TEST1234567',
            user_id=user.id,
            machine_code='',
            is_active=True,
            created_at=datetime.utcnow(),
            activated_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(days=30)
        )
        db.session.add(card)
        db.session.commit()
        print('[OK] 创建卡密: TEST1234567 (有效期30天)')
    else:
        card.user_id = user.id
        db.session.commit()
        print('[INFO] 卡密已存在, 更新关联用户')

    print()
    print('登录信息:')
    print('  邮箱: test@email.cn')
    print('  密码: 123456')
    print('  卡密: TEST1234567')

    c = Card.query.filter_by(card_key='TEST1234567').first()
    print(f'卡密状态: active={c.is_active}, expires_at={c.expires_at}')
    print(f'关联用户: {c.user.email if c.user else "无"}')

    # 验证密码
    u = User.query.filter_by(email='test@email.cn').first()
    pw_ok = u.check_password('123456')
    print(f'密码验证: {pw_ok}')
